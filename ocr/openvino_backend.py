"""PP-OCRv6 的 OpenVINO Plugin EP 接入，与标准 ONNX Runtime 共用会话接口。"""

import json
import threading

_plugin_lock = threading.Lock()
_registered_runtime = None


def create_plugin_session(model_path, ort, settings):
    """显式选择 Intel GPU；插件和 CPU 共用标准 ORT，不安装互斥的旧发行包。"""
    global _registered_runtime
    import onnxruntime_ep_openvino as plugin

    with _plugin_lock:
        if _registered_runtime is not ort:
            ort.register_execution_provider_library('scriptgrid_openvino', plugin.get_library_path())
            _registered_runtime = ort
    ep_name = plugin.get_ep_name()
    requested = f'GPU.{settings.device_id}'
    devices = [device for device in ort.get_ep_devices()
               if device.ep_name == ep_name and device.ep_metadata.get('ov_device') in
               ({requested, 'GPU'} if settings.device_id == 0 else {requested})]
    if not devices:
        raise RuntimeError(f'未发现 Intel {requested}，请检查核显直通和用户态驱动')
    device = devices[0]
    device_name = device.ep_metadata['ov_device']
    options = ort.SessionOptions()
    options.intra_op_num_threads = settings.intra_threads
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    options.enable_mem_pattern = False
    options.enable_cpu_mem_arena = not settings.low_memory
    options.add_provider_for_devices([device], {'load_config': json.dumps({device_name: {
        'INFERENCE_PRECISION_HINT': 'f32', 'NUM_STREAMS': '1', 'PERFORMANCE_HINT': 'LATENCY',
    }})})
    # providers 参数会覆盖 SessionOptions 中注册的插件设备；CPU 算子后备由 ORT 默认提供。
    session = ort.InferenceSession(str(model_path), sess_options=options, enable_fallback=0)
    if ep_name not in session.get_providers():
        raise RuntimeError('OpenVINO 插件未加入 Session，不能将 CPU 推理标记为 GPU')
    return session
