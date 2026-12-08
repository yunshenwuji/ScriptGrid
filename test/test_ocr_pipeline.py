"""PP-OCRv6 链路回归：会话生命周期、语言契约、结果适配与图像像素。"""

from dataclasses import replace
import os
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import constants
from exceptions import ConversionCancelled, OcrRecognitionError
from imagemaker import _decode_rle_plane, px_rgb_a, read_rle_bytes
from ocr import runtime
from ocr.engine import SupOcrEngine
from ocr.language_detector import validate_language_codes
from parsers import sup_parser
from pgsreader import InvalidSegmentError, PGSReader, Palette

SETTINGS = runtime.RuntimeSettings('desktop', 'cpu', 2, 1, 2, 0, 0.5, 3600, 60, 0)


class FakeSession:
    def __init__(self, path, inputs='input'):
        self.path = path
        self.input_name = inputs
        self.closed = False
        self.calls = []

    def get_inputs(self):
        return [SimpleNamespace(name=self.input_name)]

    def get_outputs(self):
        return [SimpleNamespace(name='output')]

    def get_providers(self):
        return ['CPUExecutionProvider']

    def run(self, output_names, inputs):
        self.calls.append(inputs)
        return [np.asarray([1], dtype=np.float32)]

    def close(self):
        self.closed = True


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.paths = [self.root / name for name in ('detection.onnx', 'chinese.onnx', 'english.onnx')]
        for path in self.paths:
            path.write_bytes(b'model')
        runtime.release_current_thread_resources()
        runtime.begin_task()
        self.addCleanup(runtime.end_task)
        self.addCleanup(runtime.release_current_thread_resources)
        self.settings_patch = patch.object(runtime, 'get_settings', return_value=SETTINGS)
        self.settings_patch.start()
        self.addCleanup(self.settings_patch.stop)
        self.created = []

        def create(path, **kwargs):
            native = FakeSession(path)
            self.created.append((native, kwargs))
            return native

        self.ort = SimpleNamespace(
            SessionOptions=SimpleNamespace,
            ExecutionMode=SimpleNamespace(ORT_SEQUENTIAL='sequential'),
            InferenceSession=Mock(side_effect=create),
        )
        self.ort_patch = patch.object(runtime, '_load_ort', return_value=self.ort)
        self.ort_patch.start()
        self.addCleanup(self.ort_patch.stop)

    def test_sessions_are_reused_and_old_recognizer_is_released(self):
        state = runtime.get_state()
        detection = state.session('detection', self.paths[0])
        first = state.session('recognition', self.paths[1])
        first_native = first.native
        self.assertIs(first, state.session('recognition', self.paths[1]))
        second = state.session('recognition', self.paths[2])
        self.assertTrue(first_native.closed)
        self.assertIsNone(first.native)
        self.assertIs(detection, state.sessions['detection'])
        self.assertIs(second, state.sessions['recognition'])
        self.assertEqual(len(state.sessions), 2)
        self.assertEqual(len(self.created), 3)

    def test_model_file_change_invalidates_session(self):
        state = runtime.get_state()
        first = state.session('detection', self.paths[0])
        native = first.native
        self.paths[0].write_bytes(b'changed-model')
        self.assertIsNot(first, state.session('detection', self.paths[0]))
        self.assertTrue(native.closed)

    def test_closed_session_is_not_reused(self):
        state = runtime.get_state()
        first = state.session('detection', self.paths[0])
        first.close()
        self.assertIsNot(first, state.session('detection', self.paths[0]))

    def test_low_memory_disables_retained_arenas(self):
        with patch.object(runtime, 'get_settings', return_value=replace(SETTINGS, profile='low_memory')):
            runtime.get_state().session('detection', self.paths[0])
        options = self.created[0][1]['sess_options']
        self.assertFalse(options.enable_cpu_mem_arena)
        self.assertFalse(options.enable_mem_pattern)
        self.assertEqual(options.intra_op_num_threads, 2)

    def test_workers_do_not_share_session_objects(self):
        sessions = []

        def work():
            sessions.append(runtime.get_state().session('detection', self.paths[0]))
            runtime.release_current_thread_resources()

        threads = [threading.Thread(target=work) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(len(sessions), 2)
        self.assertIsNot(sessions[0], sessions[1])

    def test_unified_reader_is_shared_across_supported_languages(self):
        def make_reader(**kwargs):
            runtime.get_state().session('detection', self.paths[0])
            runtime.get_state().session('recognition', self.paths[1])
            return SimpleNamespace(close=Mock(), **kwargs)

        factory = Mock(side_effect=make_reader)
        with patch.object(runtime, '_prepare_adapter', return_value=factory):
            with patch('ocr.model_assets.resolve_models', return_value=(self.paths[0].parent, self.paths[1].parent, ('verified',))):
                first = runtime.get_reader(['auto'])
                self.assertIs(first, runtime.get_reader(['en']))
                self.assertIs(first, runtime.get_reader(['ch_sim']))
                self.assertIs(first, runtime.get_reader(['ja']))
        self.assertEqual(factory.call_count, 1)
        self.assertEqual(len(runtime.get_state().readers), 1)
        self.assertEqual(len(self.created), 2)
        self.assertFalse(first.use_textline_orientation)
        self.assertEqual(first.text_rec_score_thresh, 0)
        runtime.release_current_thread_resources()
        first.close.assert_called_once()

    def test_failed_pipeline_initialization_releases_partial_sessions(self):
        def fail(**kwargs):
            runtime.get_state().session('detection', self.paths[0])
            raise RuntimeError('模拟识别模型初始化失败')
        with patch.object(runtime, '_prepare_adapter', return_value=fail):
            with patch('ocr.model_assets.resolve_models', return_value=(self.root, self.root, ('verified',))):
                with self.assertRaises(RuntimeError):
                    runtime.get_reader(['auto'])
        self.assertFalse(runtime.get_state().sessions)
        self.assertFalse(runtime.get_state().readers)
        self.assertTrue(self.created[0][0].closed)

    def test_status_does_not_initialize_models(self):
        self.ort.InferenceSession.reset_mock()
        runtime.get_runtime_status()
        self.ort.InferenceSession.assert_not_called()

    def test_gpu_run_failure_rebinds_inputs_and_remembers_fallback(self):
        gpu = FakeSession(self.paths[0], inputs='openvino_alias')
        gpu.run = Mock(side_effect=RuntimeError('模拟 GPU 故障'))
        state = runtime.get_state()
        state.failures.clear()
        with patch.object(runtime, 'get_settings', return_value=replace(SETTINGS, backend='openvino')):
            with patch('ocr.openvino_backend.create_plugin_session', return_value=gpu) as factory:
                session = state.session('detection', self.paths[0])
                session.run(None, {'openvino_alias': np.zeros((1,), dtype=np.float32)})
                self.assertTrue(gpu.closed)
                self.assertEqual(session.backend, 'cpu')
                self.assertIn('input', self.created[-1][0].calls[0])
                state.release()
                state.session('detection', self.paths[0])
                self.assertEqual(factory.call_count, 1)
        self.assertEqual(runtime.task_metrics()['counts']['backend_fallbacks'], 1)

    def test_directml_uses_sequential_session_and_disabled_memory_pattern(self):
        gpu = FakeSession(self.paths[0])
        gpu.get_providers = lambda: ['DmlExecutionProvider', 'CPUExecutionProvider']
        self.ort.get_available_providers = lambda: ['DmlExecutionProvider', 'CPUExecutionProvider']
        state = runtime.get_state()
        state.failures.clear()
        settings = replace(SETTINGS, backend='directml', device_id=2)
        with patch.object(runtime, 'get_settings', return_value=settings):
            with patch.object(self.ort, 'InferenceSession', return_value=gpu) as create:
                session = state.session('detection', self.paths[0])
        options = create.call_args.kwargs['sess_options']
        self.assertFalse(options.enable_mem_pattern)
        self.assertEqual(options.execution_mode, 'sequential')
        self.assertEqual(create.call_args.kwargs['providers'][0][1]['device_id'], 2)
        self.assertEqual(session.backend, 'directml')
        self.assertEqual(create.call_args.kwargs['enable_fallback'], 0)

    def test_missing_directml_provider_falls_back_to_same_runtime_cpu(self):
        self.ort.get_available_providers = lambda: ['CPUExecutionProvider']
        state = runtime.get_state()
        state.failures.clear()
        with patch.object(runtime, 'get_settings', return_value=replace(SETTINGS, backend='directml')):
            session = state.session('detection', self.paths[0])
        self.assertEqual(session.backend, 'cpu')
        self.assertEqual(self.created[-1][1]['providers'], ['CPUExecutionProvider'])
        self.assertEqual(runtime.task_metrics()['counts']['backend_fallbacks'], 1)

    def test_idle_worker_releases_models(self):
        state = runtime.get_state()
        session = state.session('detection', self.paths[0])
        native = session.native
        state.last_used = 0
        with patch.object(runtime, 'get_settings', return_value=replace(SETTINGS, idle_release=10)):
            with patch.object(runtime.time, 'monotonic', return_value=11):
                runtime.release_if_idle()
        self.assertTrue(native.closed)
        self.assertFalse(state.sessions)

    def test_incompatible_dependency_is_not_silently_accepted(self):
        with patch.object(runtime, '_reader_class', None):
            with patch.object(runtime.importlib.metadata, 'version', return_value='9.9.9'):
                with self.assertRaises(OcrRecognitionError):
                    runtime._prepare_adapter()

    def test_timed_stages_count_failed_and_successful_calls(self):
        with runtime.measure('recognition_inference'):
            pass
        with self.assertRaises(RuntimeError):
            with runtime.measure('recognition_inference'):
                raise RuntimeError('模拟识别失败')
        metrics = runtime.task_metrics()
        self.assertEqual(metrics['counts']['recognition_inference_calls'], 2)
        self.assertIn('recognition_inference', metrics['seconds'])

    def test_ocr_failure_is_not_a_normal_empty_result(self):
        engine = SupOcrEngine.__new__(SupOcrEngine)
        engine.reader = Mock()
        engine.reader.predict_iter.side_effect = RuntimeError('模拟识别失败')
        with self.assertRaises(OcrRecognitionError):
            engine.recognize_subtitle_text(Image.new('RGB', (200, 50)))
        self.assertEqual(runtime.task_metrics()['counts']['ocr_failures'], 1)


class OpenVinoAdapterTests(unittest.TestCase):
    def setUp(self):
        from ocr import openvino_backend
        self.backend = openvino_backend
        self.device = SimpleNamespace(ep_name='OpenVINO', ep_metadata={'ov_device': 'GPU.0'})
        self.plugin = SimpleNamespace(get_ep_name=lambda: 'OpenVINO', get_library_path=lambda: 'mock-plugin')
        self.options = SimpleNamespace(add_provider_for_devices=Mock())
        self.session = SimpleNamespace(get_providers=lambda: ['OpenVINO', 'CPUExecutionProvider'])
        self.ort = SimpleNamespace(
            register_execution_provider_library=Mock(),
            get_ep_devices=Mock(return_value=[self.device]),
            SessionOptions=lambda: self.options,
            ExecutionMode=SimpleNamespace(ORT_SEQUENTIAL='sequential'),
            InferenceSession=Mock(return_value=self.session),
        )
        patches = [patch.dict(sys.modules, {'onnxruntime_ep_openvino': self.plugin}),
                   patch.object(openvino_backend, '_registered_runtime', None)]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)

    def test_plugin_keeps_fp32_single_stream_and_explicit_gpu(self):
        import json
        settings = replace(SETTINGS, backend='openvino', profile='low_memory')
        result = self.backend.create_plugin_session('model.onnx', self.ort, settings)
        self.assertIs(result, self.session)
        devices, parameters = self.options.add_provider_for_devices.call_args.args
        self.assertEqual(devices, [self.device])
        self.assertEqual(json.loads(parameters['load_config']), {'GPU.0': {
            'INFERENCE_PRECISION_HINT': 'f32', 'NUM_STREAMS': '1', 'PERFORMANCE_HINT': 'LATENCY'}})
        self.assertFalse(self.options.enable_mem_pattern)
        self.assertFalse(self.options.enable_cpu_mem_arena)
        self.assertNotIn('providers', self.ort.InferenceSession.call_args.kwargs)
        self.assertEqual(self.ort.InferenceSession.call_args.kwargs['enable_fallback'], 0)
        self.backend.create_plugin_session('model.onnx', self.ort, settings)
        self.ort.register_execution_provider_library.assert_called_once()

    def test_missing_requested_gpu_does_not_silently_select_another_device(self):
        with self.assertRaisesRegex(RuntimeError, 'GPU.1'):
            self.backend.create_plugin_session('model.onnx', self.ort, replace(SETTINGS, device_id=1))
        self.ort.InferenceSession.assert_not_called()

    def test_cpu_only_session_is_not_reported_as_gpu(self):
        self.session.get_providers = lambda: ['CPUExecutionProvider']
        with self.assertRaisesRegex(RuntimeError, '不能将 CPU'):
            self.backend.create_plugin_session('model.onnx', self.ort, SETTINGS)


class RuntimeImportTests(unittest.TestCase):
    def test_single_distribution_imports_normally_without_changing_paths(self):
        for package in ('onnxruntime', 'onnxruntime-directml'):
            def version(name):
                if name == package:
                    return '1.0.0'
                raise runtime.importlib.metadata.PackageNotFoundError(name)
            paths = list(sys.path)
            module = SimpleNamespace()
            with self.subTest(package=package), patch.object(runtime, '_ort', None):
                with patch.object(runtime.importlib.metadata, 'version', side_effect=version):
                    with patch.object(runtime.importlib, 'import_module', return_value=module) as load:
                        self.assertIs(runtime._load_ort(), module)
                        self.assertIs(runtime._load_ort(), module)
                        load.assert_called_once_with('onnxruntime')
            self.assertEqual(sys.path, paths)

    def test_conflicting_distributions_fail_before_native_import(self):
        with patch.object(runtime, '_ort', None):
            with patch.object(runtime.importlib.metadata, 'version', return_value='1.0.0'):
                with patch.object(runtime.importlib, 'import_module') as load:
                    with self.assertRaisesRegex(OcrRecognitionError, '混装'):
                        runtime._load_ort()
                    load.assert_not_called()

    def test_native_import_error_is_actionable(self):
        with patch.object(runtime, '_ort', None):
            with patch.object(runtime.importlib.metadata, 'version', side_effect=runtime.importlib.metadata.PackageNotFoundError):
                with patch.object(runtime.importlib, 'import_module', side_effect=ImportError('模拟 DLL 故障')):
                    with self.assertRaisesRegex(OcrRecognitionError, '平台锁'):
                        runtime._load_ort()


class BackendInstallerTests(unittest.TestCase):
    def test_only_openvino_remains_an_optional_install(self):
        from tools.install_ocr_backend import backend_requirement
        package, version = backend_requirement('openvino')
        self.assertEqual(package, 'onnxruntime-ep-openvino')
        self.assertTrue(version)
        with self.assertRaises(RuntimeError):
            backend_requirement('directml')

    def test_openvino_installs_with_uv_into_current_interpreter(self):
        from tools import install_ocr_backend as installer
        for prefix in ('/app/.venv', '/usr/local'):
            with self.subTest(prefix=prefix), patch.object(installer.sys, 'platform', 'linux'):
                with patch.object(installer.platform, 'machine', return_value='x86_64'):
                    with patch.object(installer.sys, 'prefix', prefix), patch.object(installer.sys, 'base_prefix', '/usr/local'):
                        with patch.object(installer.subprocess, 'run') as run:
                            installer.install_plugin(['--index-url', 'https://pypi.org/simple'])
                            command = run.call_args.args[0]
                            self.assertEqual(command[:3], ['uv', 'pip', 'install'])
                            self.assertEqual(command[command.index('--python') + 1], sys.executable)
                            self.assertEqual('--system' in command, prefix == '/usr/local')
                            self.assertNotIn('--target', command)
                            self.assertTrue(run.call_args.kwargs['check'])

    def test_windows_rejects_linux_plugin_install_without_modifying_environment(self):
        from tools import install_ocr_backend as installer
        with patch.object(installer.sys, 'platform', 'win32'), patch.object(installer.subprocess, 'run') as run:
            with self.assertRaisesRegex(RuntimeError, 'Linux'):
                installer.install_plugin([])
            run.assert_not_called()


class DependencyLockTests(unittest.TestCase):
    def test_platform_markers_select_only_one_runtime(self):
        from tools.lock_dependencies import ROOT, pins, RUNTIMES
        declarations = (ROOT / 'requirements.txt').read_text(encoding='utf-8')
        self.assertEqual(RUNTIMES.intersection(pins(declarations, 'windows')), {'onnxruntime-directml'})
        self.assertEqual(RUNTIMES.intersection(pins(declarations, 'linux')), {'onnxruntime'})

    def test_hashes_and_markers_are_parsed_without_host_platform_leakage(self):
        from tools.lock_dependencies import pins
        declarations = 'example==1.0; sys_platform == "linux" \\\n    --hash=sha256:abc\n# 注释\n'
        self.assertEqual(pins(declarations, 'windows'), {})
        self.assertEqual(pins(declarations, 'linux'), {'example': '1.0'})

    def test_current_platform_locks_match_declarations(self):
        from tools.lock_dependencies import check
        check()

    def test_conflicting_lock_runtime_is_rejected(self):
        from tools import lock_dependencies as locks
        declarations = 'onnxruntime-directml==1.0; sys_platform == "win32"\nonnxruntime==1.0; sys_platform != "win32"\n'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'requirements.txt').write_text(declarations, encoding='utf-8')
            (root / 'requirements-windows-py313.lock').write_text('onnxruntime-directml==1.0\nonnxruntime==1.0\n', encoding='utf-8')
            with patch.object(locks, 'ROOT', root), self.assertRaisesRegex(RuntimeError, '必须且只能'):
                locks.check()


class ConfigurationTests(unittest.TestCase):
    def tearDown(self):
        runtime.get_settings.cache_clear()

    def test_low_memory_enforces_one_worker(self):
        with patch.dict(os.environ, {'SCRIPTGRID_OCR_PROFILE': 'low_memory', 'SCRIPTGRID_OCR_WORKERS': '8'}, clear=True):
            runtime.get_settings.cache_clear()
            settings = runtime.get_settings()
            self.assertEqual(settings.workers, 1)
            self.assertEqual(settings.intra_threads, constants.OCR_LOW_MEMORY_THREADS)
            self.assertEqual(settings.tier, 'medium')

    def test_desktop_and_low_memory_both_default_to_medium(self):
        for profile in ('desktop', 'low_memory'):
            with self.subTest(profile=profile), patch.dict(os.environ, {'SCRIPTGRID_OCR_PROFILE': profile}, clear=True):
                runtime.get_settings.cache_clear()
                self.assertEqual(runtime.get_settings().tier, 'medium')

    def test_explicit_model_tier_still_overrides_default(self):
        with patch.dict(os.environ, {'SCRIPTGRID_OCR_MODEL_TIER': 'small'}, clear=True):
            runtime.get_settings.cache_clear()
            self.assertEqual(runtime.get_settings().tier, 'small')

    def test_model_preparer_and_docker_default_to_medium(self):
        from tools import prepare_ocr_models
        with patch.object(sys, 'argv', ['prepare_ocr_models.py', '--verify-only']):
            with patch.object(prepare_ocr_models, 'resolve_models') as verify:
                self.assertEqual(prepare_ocr_models.main(), 0)
                self.assertEqual(verify.call_args.args[0], 'medium')
        dockerfile = Path(__file__).resolve().parent.parent / 'Dockerfile'
        self.assertIn('ARG OCR_MODEL_TIER=medium', dockerfile.read_text(encoding='utf-8').splitlines())

    def test_invalid_settings_fail_explicitly(self):
        for name, value in [('BACKEND', 'unknown'), ('INTRA_THREADS', '0'), ('PROGRESS_INTERVAL', 'nan')]:
            with self.subTest(name=name), patch.dict(os.environ, {'SCRIPTGRID_OCR_' + name: value}, clear=True):
                runtime.get_settings.cache_clear()
                with self.assertRaises(ValueError):
                    runtime.get_settings()


class ImageTests(unittest.TestCase):
    def setUp(self):
        runtime.begin_task()
        self.addCleanup(runtime.end_task)

    def test_rle_plane_matches_original_left_padding(self):
        samples = [
            bytes([1, 2, 0, 0]), bytes([0, 3, 0, 0]), bytes([0, 0x40, 65, 0, 0]),
            bytes([0, 0x83, 7, 0, 0]), bytes([0, 0xc0, 65, 9, 0, 0]),
            bytes([1, 0, 0, 0, 0]),
        ]
        for data in samples:
            with self.subTest(data=data):
                old_rows = read_rle_bytes(data)
                ods = SimpleNamespace(img_data=memoryview(data), width=70, height=len(old_rows))
                expected = np.asarray([[255] * (70 - len(row)) + row for row in old_rows], dtype=np.uint8)
                np.testing.assert_array_equal(_decode_rle_plane(ods), expected)

    def test_declared_height_does_not_overallocate_for_short_rle(self):
        ods = SimpleNamespace(img_data=bytes([1, 0, 0]), width=3, height=65000)
        with patch('imagemaker.np.full', wraps=np.full) as allocate:
            result = _decode_rle_plane(ods)
        self.assertEqual(allocate.call_args.args[0], (1, 3))
        np.testing.assert_array_equal(result, [[255, 255, 1]])

    def test_alpha_table_lookup_is_equivalent(self):
        ods = SimpleNamespace(img_data=bytes([1, 2, 0, 0]), width=4, height=1)
        pds = SimpleNamespace(palette=[Palette(index, 128, 128, index) for index in range(256)])
        pixels, _, alpha = px_rgb_a(ods, pds, False)
        expected = np.asarray([[pds.palette[index].Alpha for index in row] for row in pixels], dtype=np.uint8)
        np.testing.assert_array_equal(alpha, expected)

    def test_truncated_and_overflowing_rle_is_rejected(self):
        for data in (bytes([0]), bytes([0, 0xc0, 1]), bytes([1, 2, 0, 0])):
            with self.subTest(data=data), self.assertRaises(ValueError):
                _decode_rle_plane(SimpleNamespace(img_data=data, width=1, height=1))


class PgsReaderTests(unittest.TestCase):
    @staticmethod
    def segment(kind, payload=b'', pts=90000):
        return b'PG' + pts.to_bytes(4, 'big') + bytes(4) + bytes([kind]) + len(payload).to_bytes(2, 'big') + payload

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'input.sup'

    def test_segments_reference_original_buffer(self):
        self.path.write_bytes(self.segment(0x16, bytes(11)) + self.segment(0x80))
        reader = PGSReader(self.path)
        pcs = reader.displaysets[0].segments[0]
        self.assertIsInstance(pcs.data, memoryview)
        self.assertTrue(pcs.data.readonly)
        self.assertIs(pcs.bytes.obj, reader.bytes)
        self.assertEqual(pcs.pts, 1000)
        self.assertIs(reader.displaysets, reader.displaysets)

    def test_bad_headers_lengths_and_types_are_rejected(self):
        samples = [b'PG', self.segment(0xff), self.segment(0x16, b'x'), self.segment(0x16, bytes(11))[:-1]]
        for data in samples:
            with self.subTest(data=data):
                self.path.write_bytes(data)
                with self.assertRaises(InvalidSegmentError):
                    list(PGSReader(self.path).iter_segments())

    def test_cancellation_is_propagated(self):
        self.path.write_bytes(self.segment(0x80))
        with self.assertRaises(ConversionCancelled):
            PGSReader(self.path, cancel_check=Mock(side_effect=ConversionCancelled()))


class UnifiedLanguageTests(unittest.TestCase):
    def setUp(self):
        runtime.begin_task()
        self.addCleanup(runtime.end_task)
        self.frames = [SimpleNamespace(segments=[
            SimpleNamespace(type='PCS', pts=index * 1000),
            SimpleNamespace(type='PDS'), SimpleNamespace(type='ODS'),
        ]) for index in range(2)]
        self.engine = SimpleNamespace(language_codes=['en'], recognize_subtitle_text=Mock(return_value='hello'))
        patches = [
            patch.object(sup_parser, 'PGSReader', return_value=SimpleNamespace(displaysets=self.frames)),
            patch.object(sup_parser, '_frame_ocr_key', return_value=b'same-image'),
            patch.object(sup_parser, '_decode_image', return_value=object()),
            patch.object(sup_parser, 'SupOcrEngine', return_value=self.engine),
        ]
        self.mocks = [item.start() for item in patches]
        for item in patches:
            self.addCleanup(item.stop)

    def test_manual_language_preserves_deduplication_and_timestamps(self):
        result = sup_parser.parse_sup_to_srt_structure('input.sup', target_language='en')
        self.assertEqual(self.mocks[2].call_count, 1)
        self.assertEqual(self.engine.recognize_subtitle_text.call_count, 1)
        self.assertEqual(len(result), 2)
        self.assertNotEqual(result[0][1], result[1][1])

    def test_automatic_mode_has_no_language_sampling_stage(self):
        progress = Mock()
        result = sup_parser.parse_sup_to_srt_structure('input.sup', progress_callback=progress)
        self.mocks[3].assert_called_once_with(['auto'])
        self.assertEqual(self.engine.recognize_subtitle_text.call_count, 1)
        self.assertEqual(self.mocks[2].call_count, 1)
        self.assertEqual(len(result), 2)
        self.assertNotIn('language_detection', [call.kwargs['phase'] for call in progress.call_args_list])
        self.assertNotIn('language_sample_calls', runtime.task_metrics()['counts'])

    def test_timeline_only_never_initializes_ocr(self):
        result = sup_parser.parse_sup_timeline_only('input.sup')
        self.mocks[3].assert_not_called()
        self.mocks[2].assert_not_called()
        self.assertEqual(len(result), 2)

    def test_failed_frame_does_not_poison_cache(self):
        self.engine.recognize_subtitle_text.side_effect = [OcrRecognitionError('故障'), 'recovered']
        result = sup_parser.parse_sup_to_srt_structure('input.sup', target_language='en')
        self.assertEqual(self.engine.recognize_subtitle_text.call_count, 2)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0][3], 'recovered')
        self.assertEqual(runtime.task_metrics()['counts']['failed_frames'], 1)

    def test_parser_does_not_swallow_cancellation(self):
        runtime.begin_task(Mock(side_effect=ConversionCancelled()))
        with self.assertRaises(ConversionCancelled):
            sup_parser.parse_sup_to_srt_structure('input.sup', target_language='en')


class LanguageContractTests(unittest.TestCase):
    def test_exactly_fifty_unique_languages_and_one_automatic_option(self):
        self.assertEqual(len(constants.SUPPORTED_LANGUAGES), 51)
        self.assertEqual(set(constants.SUPPORTED_LANGUAGES), set(constants.SUPPORTED_LANGUAGES_EN))
        for code in constants.SUPPORTED_LANGUAGES:
            self.assertEqual(validate_language_codes(code), [code])

    def test_aliases_preserve_existing_api_codes(self):
        self.assertEqual(validate_language_codes(['ch', 'chinese_cht', 'japan', 'german', 'french']),
                         ['ch_sim', 'ch_tra', 'ja', 'de', 'fr'])

    def test_removed_languages_are_not_silently_replaced(self):
        for code in ('ko', 'th', 'ar', 'ru', 'hi', 'bn', 'ta', 'te', 'kn', 'cyrillic', 'pi', 'unknown'):
            with self.subTest(code=code), self.assertRaises(OcrRecognitionError):
                validate_language_codes(code)

    def test_invalid_language_fails_before_model_initialization(self):
        with patch('ocr.engine.get_reader') as initialize:
            with self.assertRaises(OcrRecognitionError):
                SupOcrEngine(['ar'])
        initialize.assert_not_called()


class PaddleResultTests(unittest.TestCase):
    def setUp(self):
        self.engine = SupOcrEngine.__new__(SupOcrEngine)
        runtime.begin_task()
        self.addCleanup(runtime.end_task)

    @staticmethod
    def box(x, y):
        return [[x, y], [x + 20, y], [x + 20, y + 10], [x, y + 10]]

    def test_recognition_polygons_scores_and_reading_order(self):
        result = {'rec_texts': ['右', '低置信度', '下行', '左'], 'rec_scores': [0.9, 0.5, 0.9, 0.9],
                  'rec_polys': [self.box(30, 1), self.box(20, 0), self.box(0, 30), self.box(0, 0)],
                  'dt_polys': []}
        self.assertEqual(self.engine._postprocess_ocr_results([result]), '左 右 下行')

    def test_inconsistent_recognition_result_is_an_error(self):
        with self.assertRaises(ValueError):
            self.engine._postprocess_ocr_results([{'rec_texts': ['x'], 'rec_scores': [], 'rec_polys': []}])

    def test_rgb_input_is_converted_to_contiguous_bgr(self):
        self.engine.reader = Mock()
        self.engine.reader.predict_iter.return_value = []
        image = Image.new('RGB', (20, 10), (10, 20, 30))
        self.assertEqual(self.engine.recognize_subtitle_text(image), '')
        array = self.engine.reader.predict_iter.call_args.args[0]
        self.assertEqual(array.shape, (10, 20, 3))
        self.assertTrue(array.flags.c_contiguous)
        np.testing.assert_array_equal(array[0, 0], [30, 20, 10])

    def test_transparent_pixels_are_composited_on_white(self):
        image = Image.new('RGBA', (2, 2), (255, 0, 0, 0))
        output = self.engine._preprocess_subtitle_image(image)
        self.assertEqual(output.mode, 'RGB')
        self.assertEqual(output.getpixel((0, 0)), (255, 255, 255))

    def test_palette_image_survives_pillow_thirteen(self):
        from imagemaker import make_image, ycbcr2rgb
        ods = SimpleNamespace(img_data=bytes([1, 2, 0, 0]), width=2, height=1)
        pds = SimpleNamespace(palette=[Palette(i, 128, 128, i) for i in range(256)])
        image = make_image(ods, pds).convert('RGBA')
        colors = ycbcr2rgb(np.asarray([[i, 128, 128] for i in range(256)]))
        for index in (0, 1):
            self.assertEqual(image.getpixel((index, 0)), (*map(int, colors[index + 1]), index + 1))


if __name__ == '__main__':
    unittest.main()
