"""PaddleX 3.8 的窄范围 Runner 适配；复用项目会话，不修改第三方安装文件。"""

from contextlib import contextmanager
import inspect
from pathlib import Path
import threading

from exceptions import OcrRecognitionError

_local = threading.local()
_installed = False


def install_session_adapter():
    """只接管本线程显式构造的本地 PP-OCRv6 模型，其余 SDK 调用保持原状。"""
    global _installed
    if _installed:
        return
    from paddlex.inference.models.engines.onnxruntime import ONNXRuntimeEngine
    from paddlex.inference.models.runners.onnxruntime_runner import ONNXRuntimeRunner
    from ocr import runtime

    if not {'model_dir', 'model_file_prefix', 'config'}.issubset(inspect.signature(ONNXRuntimeRunner).parameters):
        raise OcrRecognitionError('PaddleX Runner 接口发生变化，需重新验证会话适配')
    original_builder = ONNXRuntimeEngine.get_default_runner_builder

    class ManagedRunner(ONNXRuntimeRunner):
        def _create_session(self):
            paths = getattr(_local, 'model_paths', {})
            kind = paths.get(Path(self.model_dir).resolve())
            if kind is None:
                raise OcrRecognitionError('拒绝接管未声明的 OCR 模型路径')
            return runtime.get_state().session(kind, self._get_model_path())

        def close(self):
            self.session.close()

    def get_builder(engine):
        fallback = original_builder(engine)

        def build(**kwargs):
            directory = kwargs.get('model_dir')
            paths = getattr(_local, 'model_paths', {})
            if directory is not None and Path(directory).resolve() in paths:
                return ManagedRunner(model_dir=directory, model_file_prefix='inference',
                                     config=kwargs['engine_config'])
            return fallback(**kwargs)

        return build

    ONNXRuntimeEngine.get_default_runner_builder = get_builder
    _installed = True


@contextmanager
def managed_models(detection_directory, recognition_directory):
    """SDK 初始化必须同步发生在当前工作线程；退出后不影响其他调用方。"""
    previous = getattr(_local, 'model_paths', {})
    _local.model_paths = {Path(detection_directory).resolve(): 'detection',
                          Path(recognition_directory).resolve(): 'recognition'}
    try:
        yield
    finally:
        _local.model_paths = previous
