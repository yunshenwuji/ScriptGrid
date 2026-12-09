"""SUP 有界任务队列、协作取消与临时文件生命周期。"""

from collections import deque
from dataclasses import dataclass, field
import logging
from pathlib import Path
import shutil
import threading
import time
import uuid

import constants
from exceptions import ConversionCancelled, TaskQueueFull
from ocr.runtime import (
    begin_task, end_task, get_settings, release_current_thread_resources,
    release_if_idle, task_metrics,
)

logger = logging.getLogger(__name__)
TERMINAL_STATUSES = frozenset({'complete', 'error', 'cancelled'})


@dataclass
class ConversionTask:
    task_id: str
    input_path: Path
    output_path: Path
    temp_dir: Path
    conversion_type: str
    target_language: object
    placeholder_text: str
    created_at: float
    status: str = 'queued'
    progress: dict = field(default_factory=dict)
    cancel_event: threading.Event = field(default_factory=threading.Event)
    ended_at: float | None = None
    last_progress_at: float = 0.0
    version: int = 0
    downloads: int = 0
    cleanup_pending: bool = False
    files_cleaned: bool = False

    def check_cancelled(self):
        if self.cancel_event.is_set():
            raise ConversionCancelled(constants.MSG_ERROR_TASK_CANCELLED)


class TaskManager:
    def __init__(self, settings=None, converter=None, clock=time.monotonic):
        self.settings = settings or get_settings()
        self.converter = converter
        self.clock = clock
        self.condition = threading.Condition(threading.RLock())
        self.tasks = {}
        self.pending = deque()
        self.active = set()
        self.threads = []
        self.stop_event = threading.Event()
        self.accepting = False
        self.cleaner = None
        self.listeners = set()

    def subscribe(self, loop, event):
        """只登记唤醒信号；不为 SSE 连接创建阻塞线程。"""
        listener = (loop, event)
        with self.condition:
            self.listeners.add(listener)
        return listener

    def unsubscribe(self, listener):
        with self.condition:
            self.listeners.discard(listener)

    def _notify_locked(self):
        self.condition.notify_all()
        for loop, event in tuple(self.listeners):
            try:
                loop.call_soon_threadsafe(event.set)
            except RuntimeError:
                self.listeners.discard((loop, event))

    def start(self):
        with self.condition:
            if self.accepting:
                return
            if self.threads:
                raise RuntimeError('任务管理器不能重复启动')
            self.accepting = True
            for index in range(self.settings.workers):
                thread = threading.Thread(target=self._worker, name=f'ocr-worker-{index + 1}', daemon=True)
                self.threads.append(thread)
                thread.start()
            self.cleaner = threading.Thread(target=self._cleaner, name='ocr-cleaner', daemon=True)
            self.cleaner.start()

    def submit(self, input_path, output_path, conversion_type, target_language=None, placeholder_text='请填写口述文本'):
        with self.condition:
            if not self.accepting:
                raise RuntimeError(constants.MSG_ERROR_SERVICE_STOPPING)
            # 尚未被工作线程取走的任务也占用容量，避免短时间突发请求绕过限制。
            if len(self.pending) + len(self.active) >= self.settings.workers + self.settings.queue_size:
                raise TaskQueueFull(constants.MSG_ERROR_QUEUE_FULL)
            input_path, output_path = Path(input_path), Path(output_path)
            task = ConversionTask(
                str(uuid.uuid4()), input_path, output_path, input_path.parent,
                conversion_type, target_language, placeholder_text, self.clock(),
                progress={'phase': 'queued', 'percentage': 0, 'current': 0, 'total': 0,
                          'subtitle_count': 0, 'message': '任务已加入队列'},
            )
            self.tasks[task.task_id] = task
            self.pending.append(task.task_id)
            self._notify_locked()
            return task.task_id

    def _expired(self, task):
        return (task.status in TERMINAL_STATUSES and task.ended_at is not None
                and self.clock() - task.ended_at >= self.settings.result_ttl)

    @staticmethod
    def _public_error(task, error):
        message = str(error)
        for path, label in ((task.input_path, '输入文件'), (task.output_path, '输出文件'), (task.temp_dir, '临时目录')):
            for spelling in {str(path), path.as_posix()}:
                if spelling and spelling != '.':
                    message = message.replace(spelling, label)
        return message

    def snapshot(self, task_id):
        with self.condition:
            task = self.tasks.get(task_id)
            if task is None or task.cleanup_pending or self._expired(task):
                return None
            payload = dict(task.progress)
            payload.update(status=task.status, version=task.version)
            if task.status == 'queued':
                payload['queue_position'] = list(self.pending).index(task_id) + 1
            if task.status == 'complete':
                payload['output_filename'] = task.output_path.name
            return payload

    def cancel(self, task_id):
        cleanup = None
        with self.condition:
            task = self.tasks.get(task_id)
            if task is None or task.cleanup_pending or self._expired(task):
                return None
            if task.status in TERMINAL_STATUSES:
                return self.snapshot(task_id)
            task.cancel_event.set()
            if task.status == 'queued':
                self.pending.remove(task_id)
                task.status = 'cancelled'
                task.ended_at = self.clock()
                task.progress.update(phase='cancelled', message=constants.MSG_ERROR_TASK_CANCELLED)
                cleanup = task
            else:
                task.status = 'cancelling'
                task.progress.update(phase='cancelling', message='正在等待当前推理结束并取消任务')
            task.version += 1
            self._notify_locked()
        if cleanup:
            self._cleanup_files(cleanup)
        return self.snapshot(task_id)

    def _progress(self, task, current, total, message, **kwargs):
        task.check_cancelled()
        with self.condition:
            task.check_cancelled()
            if task.status != 'processing':
                return
            now = self.clock()
            phase = kwargs.get('phase', 'ocr_processing')
            if phase == task.progress.get('phase') and now - task.last_progress_at < self.settings.progress_interval:
                return
            task.progress.update(
                current=current, total=total, message=message, phase=phase,
                current_frame=kwargs.get('current_frame', current),
                total_frames=kwargs.get('total_frames', total),
                percentage=kwargs.get('percentage', int(current * 100 / total) if total else 0),
                subtitle_count=kwargs.get('subtitle_count', 0),
            )
            task.last_progress_at = now
            task.version += 1
            self._notify_locked()

    def _worker(self):
        try:
            while True:
                task = None
                with self.condition:
                    if not self.pending and not self.stop_event.is_set():
                        self.condition.wait(constants.OCR_WORKER_POLL_SECONDS)
                    if self.stop_event.is_set() and not self.pending:
                        return
                    if self.pending:
                        task = self.tasks[self.pending.popleft()]
                        self.active.add(task.task_id)
                        task.status = 'processing'
                        task.progress.update(phase='file_parsing', message='开始解析字幕文件')
                        task.version += 1
                        self._notify_locked()
                if task is None:
                    release_if_idle()
                    continue
                self._execute(task)
        finally:
            release_current_thread_resources()

    def _execute(self, task):
        started = self.clock()
        begin_task(task.check_cancelled)
        outcome, message = 'complete', '转换完成！'
        try:
            if self.converter is None:
                from subtitle_converter import convert_with_progress
                converter = convert_with_progress
            else:
                converter = self.converter
            task.check_cancelled()
            converter(
                str(task.input_path), str(task.output_path), task.conversion_type,
                lambda *args, **kwargs: self._progress(task, *args, **kwargs),
                target_language=task.target_language, placeholder_text=task.placeholder_text,
            )
            task.check_cancelled()
            if not task.output_path.is_file():
                raise RuntimeError('转换未生成输出文件')
        except ConversionCancelled:
            outcome, message = 'cancelled', constants.MSG_ERROR_TASK_CANCELLED
        except Exception as exc:
            outcome, message = 'error', self._public_error(task, exc)
            logger.exception('SUP 任务 %s 失败', task.task_id)
        finally:
            metrics = task_metrics()
            metrics['seconds']['total'] = round(self.clock() - started, 6)
            end_task()
            with self.condition:
                if task.cancel_event.is_set():
                    outcome, message = 'cancelled', constants.MSG_ERROR_TASK_CANCELLED
                task.status = outcome
                task.ended_at = self.clock()
                task.progress.update(phase=outcome, message=message, metrics=metrics)
                warnings = metrics['counts'].get('failed_frames', 0)
                task.progress['warning_count'] = warnings
                if warnings:
                    task.progress['warning'] = constants.MSG_WARNING_PARTIAL_OCR
                if outcome == 'complete':
                    task.progress['percentage'] = 100
                task.version += 1
                self._notify_locked()
            if outcome != 'complete':
                self._cleanup_files(task)
            with self.condition:
                self.active.discard(task.task_id)
                self._notify_locked()
            logger.info('SUP 任务 %s %s，统计：%s', task.task_id, outcome, metrics)

    def _cleanup_files(self, task):
        with self.condition:
            if task.files_cleaned:
                return True
            if task.downloads:
                return False
        try:
            shutil.rmtree(task.temp_dir)
        except FileNotFoundError:
            pass
        except OSError as exc:
            logger.warning('任务临时目录清理失败，将重试：%s', exc)
            return False
        with self.condition:
            task.files_cleaned = True
        return True

    def acquire_download(self, task_id):
        with self.condition:
            task = self.tasks.get(task_id)
            if task is None or task.cleanup_pending or task.files_cleaned or self._expired(task):
                raise KeyError(constants.MSG_ERROR_TASK_NOT_FOUND)
            if task.status != 'complete':
                raise ValueError(constants.MSG_ERROR_TASK_NOT_COMPLETE)
            if not task.output_path.is_file():
                raise FileNotFoundError('输出文件不存在')
            task.downloads += 1
            return task.output_path, task.output_path.name

    def finish_download(self, task_id):
        with self.condition:
            task = self.tasks.get(task_id)
            if task is None:
                return
            task.downloads = max(0, task.downloads - 1)
            if task.downloads:
                return
            task.cleanup_pending = True
        cleaned = self._cleanup_files(task)
        with self.condition:
            if cleaned:
                self.tasks.pop(task_id, None)
            else:
                task.cleanup_pending = False
                task.ended_at = self.clock() - self.settings.result_ttl
            self._notify_locked()

    def cleanup_expired(self):
        now = self.clock()
        with self.condition:
            candidates = []
            for task in self.tasks.values():
                if task.status not in TERMINAL_STATUSES or task.downloads or task.cleanup_pending or task.task_id in self.active:
                    continue
                expired = task.ended_at is not None and now - task.ended_at >= self.settings.result_ttl
                needs_retry = task.status in {'error', 'cancelled'} and not task.files_cleaned
                if expired or needs_retry:
                    task.cleanup_pending = True
                    candidates.append((task, expired))
        for task, expired in candidates:
            cleaned = self._cleanup_files(task)
            with self.condition:
                if expired and cleaned:
                    self.tasks.pop(task.task_id, None)
                else:
                    task.cleanup_pending = False
                self._notify_locked()

    def _cleaner(self):
        while not self.stop_event.wait(self.settings.cleanup_interval):
            self.cleanup_expired()

    def shutdown(self):
        with self.condition:
            self.accepting = False
            queued = [self.tasks[task_id] for task_id in self.pending]
            self.pending.clear()
            for task in queued:
                task.cancel_event.set()
                task.status = 'cancelled'
                task.ended_at = self.clock()
                task.progress.update(phase='cancelled', message=constants.MSG_ERROR_TASK_CANCELLED)
                task.version += 1
            for task_id in self.active:
                task = self.tasks.get(task_id)
                if task is not None and task.status not in TERMINAL_STATUSES:
                    task.cancel_event.set()
                    task.status = 'cancelling'
                    task.progress.update(phase='cancelling', message='服务正在关闭，等待当前推理结束')
                    task.version += 1
            # 先提交所有取消信号，再宣告停止；不能让排队文件清理延迟运行任务的取消。
            self.stop_event.set()
            self._notify_locked()
        for task in queued:
            self._cleanup_files(task)
        # 不强杀原生推理线程，等待其在安全边界退出后再释放文件。
        for thread in self.threads:
            thread.join()
        if self.cleaner:
            self.cleaner.join()
        with self.condition:
            remaining = [task for task in self.tasks.values() if not task.downloads]
        for task in remaining:
            self._cleanup_files(task)
