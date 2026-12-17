"""PP-OCRv6 资源配置、线程独占缓存与可选 ONNX 推理后端。"""

from collections import OrderedDict
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from functools import lru_cache
import importlib
import importlib.metadata
import logging
import math
import os
from pathlib import Path
import threading
import time
import tomllib
import weakref

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

import constants
from exceptions import OcrRecognitionError

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
_adapter_lock = threading.RLock()
_registry_lock = threading.Lock()
_registry = weakref.WeakValueDictionary()
_local = threading.local()
_ort = None
_reader_class = None


def _number(name, default, minimum=1, integer=True):
    raw = os.environ.get('SCRIPTGRID_OCR_' + name, str(default))
    try:
        value = int(raw) if integer else float(raw)
        if not math.isfinite(value) or value < minimum:
            raise ValueError
        return value
    except (ValueError, OverflowError) as exc:
        raise ValueError(f'SCRIPTGRID_OCR_{name} 必须是不小于 {minimum} 的有效数字') from exc


@dataclass(frozen=True)
class RuntimeSettings:
    profile: str
    backend: str
    intra_threads: int
    workers: int
    queue_size: int
    device_id: int
    progress_interval: float
    result_ttl: float
    cleanup_interval: float
    idle_release: float
    model_tier: str = ''

    @property
    def tier(self):
        return self.model_tier or (constants.OCR_LOW_MEMORY_MODEL_TIER if self.low_memory else constants.OCR_DESKTOP_MODEL_TIER)

    @property
    def low_memory(self):
        return self.profile == 'low_memory'


@lru_cache(maxsize=1)
def get_settings():
    profile = os.environ.get('SCRIPTGRID_OCR_PROFILE', constants.OCR_DEFAULT_PROFILE).lower()
    backend = os.environ.get('SCRIPTGRID_OCR_BACKEND', constants.OCR_DEFAULT_BACKEND).lower()
    if profile not in {'desktop', 'low_memory'}:
        raise ValueError('SCRIPTGRID_OCR_PROFILE 只支持 desktop 或 low_memory')
    if backend not in {'cpu', 'directml'}:
        raise ValueError('SCRIPTGRID_OCR_BACKEND 只支持 cpu 或 directml')
    tier = os.environ.get('SCRIPTGRID_OCR_MODEL_TIER', '').lower()
    if tier not in {'', 'small', 'medium'}:
        raise ValueError('SCRIPTGRID_OCR_MODEL_TIER 只支持 small 或 medium，二者均覆盖50语种')
    workers = _number('WORKERS', constants.OCR_DEFAULT_WORKERS)
    if profile == 'low_memory' and workers != 1:
        logger.warning('低内存模式已将 OCR 工作线程数限制为 1')
        workers = 1
    threads = constants.OCR_LOW_MEMORY_THREADS if profile == 'low_memory' else constants.OCR_DESKTOP_THREADS
    return RuntimeSettings(
        profile, backend, _number('INTRA_THREADS', threads), workers,
        _number('QUEUE_SIZE', constants.OCR_DEFAULT_QUEUE_SIZE, minimum=0),
        _number('DEVICE_ID', constants.OCR_DEFAULT_DEVICE_ID, minimum=0),
        _number('PROGRESS_INTERVAL', constants.OCR_PROGRESS_INTERVAL, minimum=constants.OCR_PROGRESS_INTERVAL, integer=False),
        _number('RESULT_TTL', constants.OCR_RESULT_TTL_SECONDS, integer=False),
        _number('CLEANUP_INTERVAL', constants.OCR_CLEANUP_INTERVAL_SECONDS, integer=False),
        _number('IDLE_RELEASE', constants.OCR_IDLE_RELEASE_SECONDS if profile == 'low_memory' else constants.OCR_DESKTOP_IDLE_RELEASE_SECONDS, minimum=0, integer=False),
        tier,
    )


def _load_ort():
    """仅从当前 Python 环境导入；CPU 与 GPU 共用同一个运行时发行包。"""
    global _ort
    if _ort is not None:
        return _ort
    with _adapter_lock:
        if _ort is not None:
            return _ort
        installed = []
        for package in ('onnxruntime', 'onnxruntime-directml', 'onnxruntime-gpu', 'onnxruntime-openvino'):
            try:
                importlib.metadata.version(package)
            except importlib.metadata.PackageNotFoundError:
                continue
            installed.append(package)
        if len(installed) > 1:
            raise OcrRecognitionError(
                f'当前环境混装了互斥的 ONNX Runtime 发行包：{", ".join(installed)}。'
                '请执行 uv sync 按 uv.lock 重建虚拟环境后重启服务。'
            )
        try:
            _ort = importlib.import_module('onnxruntime')
        except Exception as exc:
            raise OcrRecognitionError('ONNX Runtime 导入失败，请执行 uv sync 按 uv.lock 安装依赖并重启服务') from exc
        return _ort


def _prepare_adapter():
    global _reader_class
    with _adapter_lock:
        if _reader_class is not None:
            return _reader_class
        with (PROJECT_ROOT / 'pyproject.toml').open('rb') as file:
            dependencies = tomllib.load(file)['project']['dependencies']
        declared = {}
        for item in dependencies:
            requirement = Requirement(item)
            specifiers = list(requirement.specifier)
            if len(specifiers) == 1 and specifiers[0].operator == '==':
                declared[canonicalize_name(requirement.name)] = specifiers[0].version
        for package in ('paddleocr', 'paddlex'):
            version = importlib.metadata.version(package)
            if declared.get(package) != version:
                raise OcrRecognitionError(f'{package} {version} 与 pyproject.toml 声明不一致，请执行 uv sync 按 uv.lock 安装')
        _load_ort()
        # 使用显式本地模型，不在初始化时检查远程模型源或下载模型。
        os.environ.setdefault('PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK', 'True')
        module = importlib.import_module('paddleocr')
        from ocr.paddle_adapter import install_session_adapter
        install_session_adapter()
        _reader_class = module.PaddleOCR
        logger.info('已启用 PP-OCRv6 统一多语言模型；配置：%s', asdict(get_settings()))
        return _reader_class


def _model_key(path):
    path = Path(path).resolve()
    stat = path.stat()
    return str(path), stat.st_size, stat.st_mtime_ns


class RuntimeState:
    """实例只供创建它的工作线程推理；状态快照和统计可跨线程读取。"""

    def __init__(self):
        self.lock = threading.RLock()
        self.sessions = {}
        self.readers = OrderedDict()
        self.failures = {}
        self.actual_backends = {}
        self.counts = {}
        self.seconds = {}
        self.task_counts = {}
        self.task_seconds = {}
        self.cancel_check = None
        self.last_used = time.monotonic()

    def count(self, name, amount=1):
        with self.lock:
            self.counts[name] = self.counts.get(name, 0) + amount
            self.task_counts[name] = self.task_counts.get(name, 0) + amount

    def duration(self, name, elapsed):
        with self.lock:
            self.seconds[name] = self.seconds.get(name, 0.0) + elapsed
            self.task_seconds[name] = self.task_seconds.get(name, 0.0) + elapsed

    def session(self, kind, path):
        check_cancelled()
        key = (_model_key(path), get_settings())
        with self.lock:
            old = self.sessions.get(kind)
            if old is not None and old.key == key and old.native is not None:
                self.count('session_cache_hits')
                return old
            self.sessions.pop(kind, None)
            self.actual_backends.pop(kind, None)
        if old is not None:
            old.close()
        # 当前线程独占推理资源；长耗时创建不占用供状态查询使用的锁。
        session = ManagedSession(self, kind, key)
        with self.lock:
            self.sessions[kind] = session
            self.last_used = time.monotonic()
        return session

    def release(self):
        with self.lock:
            sessions = list(self.sessions.values())
            readers = [reader for reader, _ in self.readers.values()]
            self.sessions.clear()
            self.readers.clear()
            self.actual_backends.clear()
        for reader in readers:
            try:
                reader.close()
            except Exception:
                logger.warning('OCR 产线释放时发生错误', exc_info=True)
        for session in sessions:
            session.close()
        logger.debug('已释放当前 OCR 工作线程的模型缓存')


class ManagedSession:
    def __init__(self, state, kind, key):
        self.state = state
        self.kind = kind
        self.key = key
        self.lock = threading.RLock()
        self.native = None
        self.backend = 'cpu'
        self._create()

    def _cpu(self):
        ort = _load_ort()
        settings = get_settings()
        options = ort.SessionOptions()
        options.intra_op_num_threads = settings.intra_threads
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        if settings.low_memory:
            options.enable_cpu_mem_arena = False
            options.enable_mem_pattern = False
        self.state.count('session_creations')
        return ort.InferenceSession(self.key[0][0], sess_options=options, providers=['CPUExecutionProvider'])

    def _create(self, force_cpu=False):
        started = time.perf_counter()
        requested = get_settings().backend
        failure_key = (self.kind, self.key)
        try:
            if not force_cpu and requested != 'cpu' and failure_key not in self.state.failures:
                try:
                    ort = _load_ort()
                    if 'DmlExecutionProvider' not in ort.get_available_providers():
                        raise RuntimeError('当前环境的运行时没有 DirectML 执行提供程序')
                    options = ort.SessionOptions()
                    options.intra_op_num_threads = get_settings().intra_threads
                    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
                    options.enable_mem_pattern = False
                    if get_settings().low_memory:
                        options.enable_cpu_mem_arena = False
                    self.state.count('session_creations')
                    self.native = ort.InferenceSession(
                        self.key[0][0], sess_options=options, enable_fallback=0,
                        providers=[('DmlExecutionProvider', {'device_id': get_settings().device_id}), 'CPUExecutionProvider'],
                    )
                    if 'DmlExecutionProvider' not in self.native.get_providers():
                        raise RuntimeError('DirectML Session 未能启用 GPU')
                    self.backend = requested
                except Exception as exc:
                    self._remember_failure(exc)
                    self.close()
                # 在退出异常作用域、释放失败构造的 traceback 后再分配 CPU 模型。
            if self.native is None:
                self.native = self._cpu()
                self.backend = 'cpu'
            with self.state.lock:
                self.state.actual_backends[self.kind] = self.backend
        finally:
            self.state.duration('session_init', time.perf_counter() - started)

    def _remember_failure(self, exc):
        reason = str(exc)
        with self.state.lock:
            self.state.failures[(self.kind, self.key)] = reason
        self.state.count('backend_fallbacks')
        logger.warning('%s 模型的 %s 后端失败，回退 CPU：%s', self.kind, get_settings().backend, reason)

    def get_inputs(self):
        with self.lock:
            return self.native.get_inputs()

    def get_outputs(self):
        with self.lock:
            return self.native.get_outputs()

    def get_providers(self):
        with self.lock:
            return self.native.get_providers()

    def _run_once(self, output_names, inputs):
        started = time.perf_counter()
        self.state.count(self.kind + '_inferences')
        try:
            return self.native.run(output_names, inputs)
        except Exception:
            self.state.count('inference_failures')
            raise
        finally:
            self.state.duration(self.kind + '_inference', time.perf_counter() - started)

    def run(self, output_names, inputs):
        check_cancelled()
        with self.lock:
            old_names = [item.name for item in self.native.get_inputs()]
            try:
                return self._run_once(output_names, inputs)
            except Exception as exc:
                if self.backend == 'cpu':
                    raise
                self._remember_failure(exc)
            self.close()
            check_cancelled()
            self._create(force_cpu=True)
            # 回退时按同一模型的输入顺序重绑定，兼容 GPU 与 CPU 会话的端口命名差异。
            new_names = [item.name for item in self.native.get_inputs()]
            if len(new_names) != len(old_names):
                raise OcrRecognitionError('后端回退后的模型输入数量不一致')
            rebound = {new: inputs[old] for old, new in zip(old_names, new_names)}
            return self._run_once(output_names, rebound)

    def close(self):
        with self.lock:
            native, self.native = self.native, None
            if native is not None and hasattr(native, 'close'):
                native.close()


def get_state():
    state = getattr(_local, 'state', None)
    if state is None:
        state = RuntimeState()
        _local.state = state
        with _registry_lock:
            _registry[threading.get_ident()] = state
    return state


def get_reader(language_codes):
    # 语言参数由入口验证；统一模型不因语言选择而增加缓存副本。
    from ocr.model_assets import resolve_models
    from ocr.paddle_adapter import managed_models
    settings = get_settings()
    detection, recognition, fingerprint = resolve_models(settings.tier)
    reader_class = _prepare_adapter()
    state = get_state()
    key = (settings.tier, settings)
    with state.lock:
        cached = state.readers.get(key)
        if cached and cached[1] == fingerprint and len(state.sessions) == 2 and all(s.native is not None for s in state.sessions.values()):
            state.count('reader_cache_hits')
            return cached[0]
    state.release()
    check_cancelled()
    try:
        with _adapter_lock, measure('reader_init'), managed_models(detection, recognition):
            reader = reader_class(
                text_detection_model_name=detection.name, text_recognition_model_name=recognition.name,
                text_detection_model_dir=str(detection), text_recognition_model_dir=str(recognition),
                use_doc_orientation_classify=False, use_doc_unwarping=False, use_textline_orientation=False,
                text_rec_score_thresh=0, text_recognition_batch_size=constants.OCR_RECOGNITION_BATCH_SIZE,
                device='cpu', engine='onnxruntime',
                engine_config={'providers': ['CPUExecutionProvider'],
                               'intra_op_num_threads': settings.intra_threads,
                               'execution_mode': 'sequential', 'enable_mem_pattern': False,
                               'enable_cpu_mem_arena': not settings.low_memory},
            )
    except BaseException:
        state.release()
        raise
    with state.lock:
        state.readers[key] = (reader, fingerprint)
    increment('reader_creations')
    return reader


def increment(name, amount=1):
    get_state().count(name, amount)


@contextmanager
def measure(name):
    started = time.perf_counter()
    try:
        yield
    finally:
        state = get_state()
        state.duration(name, time.perf_counter() - started)
        state.count(name + '_calls')


def begin_task(cancel_check=None):
    state = get_state()
    with state.lock:
        state.task_counts = {}
        state.task_seconds = {}
        state.cancel_check = cancel_check
        state.last_used = time.monotonic()


def end_task():
    state = get_state()
    with state.lock:
        state.cancel_check = None
        state.last_used = time.monotonic()


def check_cancelled():
    state = getattr(_local, 'state', None)
    if state is not None and state.cancel_check:
        state.cancel_check()


def task_metrics():
    state = get_state()
    with state.lock:
        return {'counts': dict(state.task_counts), 'seconds': {k: round(v, 6) for k, v in state.task_seconds.items()}}


def release_current_thread_resources():
    state = getattr(_local, 'state', None)
    if state is not None:
        state.release()


def release_if_idle():
    state = getattr(_local, 'state', None)
    limit = get_settings().idle_release
    if state is not None and limit and time.monotonic() - state.last_used >= limit:
        state.release()
        state.last_used = time.monotonic()


def get_runtime_status():
    """只读取已有状态，不导入推理框架，不加载或预热模型。"""
    with _registry_lock:
        states = list(_registry.values())
    snapshots = []
    for state in states:
        with state.lock:
            snapshots.append({
                'sessions': len(state.sessions), 'readers': len(state.readers),
                'actual_backends': dict(state.actual_backends),
                'fallback_reasons': list(dict.fromkeys(state.failures.values())),
                'counts': dict(state.counts),
                'seconds': {k: round(v, 6) for k, v in state.seconds.items()},
            })
    settings = get_settings()
    return {'settings': asdict(settings), 'engine': 'PP-OCRv6', 'model_tier': settings.tier,
            'supported_language_count': len(constants.SUPPORTED_LANGUAGES) - 1,
            'initialized': any(snapshot['sessions'] for snapshot in snapshots), 'workers': snapshots}
