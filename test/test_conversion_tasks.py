"""任务队列与文件租约回归；模拟转换函数，不执行真实 OCR。由用户手动运行。"""

import asyncio
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import constants
from conversion_tasks import TaskManager
from exceptions import TaskQueueFull
from ocr import runtime

SETTINGS = runtime.RuntimeSettings('desktop', 'cpu', 2, 1, 2, 0, 0.5, 3600, 60, 0)


class TaskManagerTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.sequence = 0

    def paths(self):
        self.sequence += 1
        directory = self.root / str(self.sequence)
        directory.mkdir()
        source = directory / 'input.sup'
        source.write_bytes(b'placeholder')
        return source, directory / 'output.srt'

    @staticmethod
    def successful_converter(input_path, output_path, conversion_type, callback, **kwargs):
        callback(1, 1, '完成解析', phase='writing', subtitle_count=1)
        Path(output_path).write_text('output', encoding='utf-8')

    def manager(self, converter=None, settings=SETTINGS, clock=time.monotonic, start=True):
        manager = TaskManager(settings, converter or self.successful_converter, clock=clock)
        if start:
            manager.start()
        else:
            manager.accepting = True
        self.addCleanup(manager.shutdown)
        return manager

    def wait_for(self, predicate):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if predicate():
                return
            time.sleep(0.01)
        self.fail('等待模拟任务状态超时')

    def wait_terminal(self, manager, task_id, expected):
        self.wait_for(lambda: (manager.snapshot(task_id) or {}).get('status') == expected)
        self.wait_for(lambda: task_id not in manager.active)

    def test_bounded_queue_and_queued_cancellation(self):
        entered, release = threading.Event(), threading.Event()

        def blocked(*args, **kwargs):
            entered.set()
            release.wait(5)
            self.successful_converter(*args, **kwargs)

        manager = self.manager(blocked)
        self.addCleanup(release.set)
        first = manager.submit(*self.paths(), 'sup_to_srt')
        self.assertTrue(entered.wait(5))
        queued_paths = self.paths()
        second = manager.submit(*queued_paths, 'sup_to_srt')
        third = manager.submit(*self.paths(), 'sup_to_srt')
        with self.assertRaises(TaskQueueFull):
            manager.submit(*self.paths(), 'sup_to_srt')
        self.assertEqual(manager.snapshot(third)['queue_position'], 2)
        self.assertEqual(manager.cancel(second)['status'], 'cancelled')
        self.assertFalse(queued_paths[0].parent.exists())
        self.assertEqual(manager.snapshot(third)['queue_position'], 1)
        release.set()
        self.wait_terminal(manager, first, 'complete')
        self.wait_terminal(manager, third, 'complete')

    def test_running_cancel_waits_for_native_boundary_before_cleanup(self):
        entered, release = threading.Event(), threading.Event()

        def native_work(input_path, output_path, kind, callback, **kwargs):
            entered.set()
            release.wait(5)
            callback(1, 1, '原生调用已返回', phase='ocr_processing')
            Path(output_path).write_text('不应写出', encoding='utf-8')

        manager = self.manager(native_work)
        self.addCleanup(release.set)
        source, output = self.paths()
        task_id = manager.submit(source, output, 'sup_to_srt')
        self.assertTrue(entered.wait(5))
        self.assertEqual(manager.cancel(task_id)['status'], 'cancelling')
        self.assertTrue(source.parent.exists())
        release.set()
        self.wait_terminal(manager, task_id, 'cancelled')
        self.assertFalse(source.parent.exists())

    def test_failures_clean_files_and_keep_error_record(self):
        def fail(*args, **kwargs):
            raise RuntimeError('模拟转换失败')

        manager = self.manager(fail)
        source, output = self.paths()
        task_id = manager.submit(source, output, 'sup_to_srt')
        self.wait_terminal(manager, task_id, 'error')
        self.assertFalse(source.parent.exists())
        self.assertIn('模拟转换失败', manager.snapshot(task_id)['message'])

    def test_download_lease_blocks_expiry_cleanup(self):
        now = [0.0]
        manager = self.manager(clock=lambda: now[0])
        source, output = self.paths()
        task_id = manager.submit(source, output, 'sup_to_srt')
        self.wait_terminal(manager, task_id, 'complete')
        path, filename = manager.acquire_download(task_id)
        self.assertEqual(path, output)
        self.assertEqual(filename, output.name)
        now[0] = SETTINGS.result_ttl + 1
        manager.cleanup_expired()
        self.assertTrue(output.exists())
        # 已开始的传输继续受保护，但过期后新的查询/下载不能继续访问结果。
        self.assertIsNone(manager.snapshot(task_id))
        with self.assertRaises(KeyError):
            manager.acquire_download(task_id)
        manager.finish_download(task_id)
        self.assertFalse(source.parent.exists())
        self.assertIsNone(manager.snapshot(task_id))

    def test_parallel_downloads_release_only_after_last_sender(self):
        manager = self.manager()
        source, output = self.paths()
        task_id = manager.submit(source, output, 'sup_to_srt')
        self.wait_terminal(manager, task_id, 'complete')
        manager.acquire_download(task_id)
        manager.acquire_download(task_id)
        manager.finish_download(task_id)
        self.assertTrue(output.exists())
        manager.finish_download(task_id)
        self.assertFalse(output.exists())

    def test_abandoned_result_expires(self):
        now = [0.0]
        manager = self.manager(clock=lambda: now[0])
        source, output = self.paths()
        task_id = manager.submit(source, output, 'sup_to_srt')
        self.wait_terminal(manager, task_id, 'complete')
        now[0] = SETTINGS.result_ttl + 1
        manager.cleanup_expired()
        self.assertFalse(source.parent.exists())
        self.assertIsNone(manager.snapshot(task_id))
        with self.assertRaises(KeyError):
            manager.acquire_download(task_id)

    def test_expired_access_does_not_wait_for_cleanup_sweep(self):
        now = [0.0]
        manager = self.manager(clock=lambda: now[0])
        source, output = self.paths()
        task_id = manager.submit(source, output, 'sup_to_srt')
        self.wait_terminal(manager, task_id, 'complete')
        now[0] = SETTINGS.result_ttl
        self.assertIsNone(manager.snapshot(task_id))
        self.assertIsNone(manager.cancel(task_id))
        with self.assertRaises(KeyError):
            manager.acquire_download(task_id)
        self.assertTrue(output.exists())
        manager.cleanup_expired()
        self.assertFalse(output.exists())

    def test_public_error_does_not_expose_temporary_paths(self):
        def fail(input_path, output_path, *args, **kwargs):
            raise RuntimeError(f'{input_path} 无效，目标为 {output_path}')

        manager = self.manager(fail)
        source, output = self.paths()
        task_id = manager.submit(source, output, 'sup_to_srt')
        self.wait_terminal(manager, task_id, 'error')
        message = manager.snapshot(task_id)['message']
        self.assertNotIn(str(source.parent), message)
        self.assertIn('输入文件', message)
        self.assertIn('输出文件', message)

    def test_partial_failure_is_visible_in_result(self):
        def partial(*args, **kwargs):
            runtime.increment('failed_frames', 2)
            self.successful_converter(*args, **kwargs)

        manager = self.manager(partial)
        task_id = manager.submit(*self.paths(), 'sup_to_srt')
        self.wait_terminal(manager, task_id, 'complete')
        payload = manager.snapshot(task_id)
        self.assertEqual(payload['warning_count'], 2)
        self.assertEqual(payload['warning'], constants.MSG_WARNING_PARTIAL_OCR)
        self.assertNotIn('output_path', payload)
        self.assertNotIn('temp_dir', payload)
        self.assertNotIn('cancel_event', payload)

    def test_missing_tasks_do_not_wait_forever(self):
        manager = self.manager()
        self.assertIsNone(manager.snapshot('missing'))
        self.assertIsNone(manager.cancel('missing'))

    def test_queue_zero_still_admits_one_worker_slot(self):
        manager = self.manager(settings=replace(SETTINGS, queue_size=0), start=False)
        manager.submit(*self.paths(), 'sup_to_srt')
        with self.assertRaises(TaskQueueFull):
            manager.submit(*self.paths(), 'sup_to_srt')

    def test_shutdown_cancels_queued_and_waits_for_running_task(self):
        entered, release = threading.Event(), threading.Event()

        def native_work(*args, **kwargs):
            entered.set()
            release.wait(5)
            runtime.check_cancelled()

        manager = self.manager(native_work)
        self.addCleanup(release.set)
        running_paths = self.paths()
        running = manager.submit(*running_paths, 'sup_to_srt')
        self.assertTrue(entered.wait(5))
        queued_paths = self.paths()
        queued = manager.submit(*queued_paths, 'sup_to_srt')
        stopping = threading.Thread(target=manager.shutdown)
        stopping.start()
        self.wait_for(lambda: manager.stop_event.is_set())
        self.assertFalse(manager.accepting)
        self.assertTrue(running_paths[0].exists())
        release.set()
        stopping.join(5)
        self.assertFalse(stopping.is_alive())
        self.assertEqual(manager.snapshot(running)['status'], 'cancelled')
        self.assertEqual(manager.snapshot(queued)['status'], 'cancelled')
        self.assertFalse(running_paths[0].parent.exists())
        self.assertFalse(queued_paths[0].parent.exists())

    def test_failed_cleanup_is_retried_without_reopening_expired_download(self):
        now = [0.0]
        manager = self.manager(clock=lambda: now[0])
        source, output = self.paths()
        task_id = manager.submit(source, output, 'sup_to_srt')
        self.wait_terminal(manager, task_id, 'complete')
        manager.acquire_download(task_id)
        with patch('conversion_tasks.shutil.rmtree', side_effect=PermissionError('文件占用')):
            manager.finish_download(task_id)
        self.assertTrue(output.exists())
        with self.assertRaises(KeyError):
            manager.acquire_download(task_id)
        manager.cleanup_expired()
        self.assertFalse(output.exists())
        self.assertNotIn(task_id, manager.tasks)

    def test_progress_is_throttled_but_phase_changes_are_immediate(self):
        now = [0.0]
        manager = self.manager(clock=lambda: now[0], start=False)
        task_id = manager.submit(*self.paths(), 'sup_to_srt')
        task = manager.tasks[task_id]
        task.status = 'processing'
        manager._progress(task, 1, 10, '开始', phase='ocr_processing')
        version = task.version
        now[0] = 0.1
        manager._progress(task, 2, 10, '下一帧', phase='ocr_processing')
        self.assertEqual(task.version, version)
        manager._progress(task, 2, 10, '写入', phase='writing')
        self.assertGreater(task.version, version)
        # 恢复实际排队状态，使关闭流程走正常的排队取消分支。
        task.status = 'queued'


class ProgressStreamTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        source = Path(self.directory.name) / 'input.sup'
        source.write_bytes(b'placeholder')
        self.manager = TaskManager(SETTINGS)
        self.manager.accepting = True
        self.addCleanup(self.manager.shutdown)
        self.task_id = self.manager.submit(source, source.with_suffix('.srt'), 'sup_to_srt')
        self.request = SimpleNamespace(
            app=SimpleNamespace(state=SimpleNamespace(task_manager=self.manager)),
            is_disconnected=AsyncMock(return_value=False),
        )

    async def test_phase_change_wakes_sse_without_polling_delay(self):
        from app import get_conversion_progress
        response = await get_conversion_progress(self.task_id, self.request)
        stream = response.body_iterator
        await anext(stream)
        waiting = asyncio.create_task(anext(stream))
        await asyncio.sleep(0)
        task = self.manager.tasks[self.task_id]
        with self.manager.condition:
            self.manager.pending.remove(self.task_id)
            task.status = 'processing'
        self.manager._progress(task, 0, 1, '正在初始化', phase='ocr_init')
        event = await asyncio.wait_for(waiting, 0.3)
        self.assertIn('ocr_init', event)
        self.assertEqual(len(self.manager.listeners), 1)
        await stream.aclose()
        self.assertFalse(self.manager.listeners)

    async def test_unchanged_state_sends_heartbeat_not_duplicate_event(self):
        from app import get_conversion_progress
        with patch('app.constants.OCR_SSE_HEARTBEAT_SECONDS', 0.02):
            response = await get_conversion_progress(self.task_id, self.request)
            stream = response.body_iterator
            self.assertTrue((await anext(stream)).startswith('data: '))
            self.assertEqual(await asyncio.wait_for(anext(stream), 1), ': keep-alive\n\n')
            await stream.aclose()
        self.assertFalse(self.manager.listeners)

    async def test_disconnection_unregisters_listener_without_cancelling_task(self):
        from app import get_conversion_progress
        response = await get_conversion_progress(self.task_id, self.request)
        stream = response.body_iterator
        await anext(stream)
        await stream.aclose()
        self.assertFalse(self.manager.listeners)
        self.assertEqual(self.manager.snapshot(self.task_id)['status'], 'queued')
        self.assertFalse(self.manager.tasks[self.task_id].cancel_event.is_set())

    async def test_missing_task_returns_http_404(self):
        from app import get_conversion_progress, HTTPException
        with self.assertRaises(HTTPException) as raised:
            await get_conversion_progress('missing', self.request)
        self.assertEqual(raised.exception.status_code, 404)
        self.assertFalse(self.manager.listeners)


class FileResponseTests(unittest.IsolatedAsyncioTestCase):
    async def test_path_handoff_is_disabled_before_cleanup(self):
        from app import CleanupFileResponse
        cleanup = Mock()
        response = CleanupFileResponse('not-opened.srt', cleanup=cleanup)
        scope = {'extensions': {'http.response.pathsend': {}, 'other': {}}}
        with patch('app.FileResponse.__call__', new=AsyncMock()) as send_file:
            await response(scope, None, None)
        forwarded_scope = send_file.call_args.args[0]
        self.assertNotIn('http.response.pathsend', forwarded_scope['extensions'])
        self.assertIn('http.response.pathsend', scope['extensions'])
        cleanup.assert_called_once()

    async def test_interrupted_response_still_releases_lease(self):
        from app import CleanupFileResponse
        cleanup = Mock()
        response = CleanupFileResponse('not-opened.srt', cleanup=cleanup)
        with patch('app.FileResponse.__call__', new=AsyncMock(side_effect=RuntimeError('模拟客户端断开'))):
            with self.assertRaises(RuntimeError):
                await response({}, None, None)
        cleanup.assert_called_once()


if __name__ == '__main__':
    unittest.main()
