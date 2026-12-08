# 述格 (ScriptGrid) Web 应用 - PP-OCRv6 官方 ONNX 模型（默认 Intel GPU，可回退 CPU）

# 使用官方 Python 3.13 slim 基础镜像
FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /usr/local/bin/uv

# 构建参数：默认安装 Intel GPU 依赖并以 openvino 后端启动；
# 纯 CPU 镜像需同时传 --build-arg ENABLE_INTEL_GPU=0 --build-arg OCR_BACKEND=cpu。
ARG ENABLE_INTEL_GPU=1
ARG OCR_BACKEND=openvino
ARG OCR_MODEL_TIER=medium

# 设置环境变量
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TZ=Asia/Shanghai \
    SCRIPTGRID_OCR_PROFILE=low_memory \
    SCRIPTGRID_OCR_BACKEND=${OCR_BACKEND} \
    SCRIPTGRID_OCR_MODEL_TIER=${OCR_MODEL_TIER} \
    PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True

# 安装系统依赖和清理缓存
RUN apt-get update && apt-get install -y \
    # OpenCV 所需的系统库（Debian Trixie 兼容版本）
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    libgomp1 \
    # ONNX Runtime 所需的系统库
    libprotobuf-dev \
    # 额外的多媒体库支持
    libgstreamer1.0-0 \
    libgstreamer-plugins-base1.0-0 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# 设置工作目录
WORKDIR /app

# 使用 uv 按 Linux 平台锁安装，安装后核对跨平台声明与运行时互斥关系。
COPY .python-version requirements.txt requirements-linux-py313.lock requirements-windows-py313.lock ./
COPY tools/lock_dependencies.py tools/lock_dependencies.py
RUN uv pip install --system --no-cache --require-hashes -r requirements-linux-py313.lock && \
    python tools/lock_dependencies.py --check

# 默认安装 GPU 依赖；使用官方固定版本驱动和 SHA256 校验，插件按哈希锁安装。
COPY requirements-ocr-backend-openvino-linux.lock ./
COPY tools/install_ocr_backend.py tools/install_ocr_backend.py
RUN if [ "$ENABLE_INTEL_GPU" = "1" ]; then \
        python tools/install_ocr_backend.py openvino --intel-driver; \
    else \
        test "$ENABLE_INTEL_GPU" = "0"; \
    fi && apt-get clean && rm -rf /var/lib/apt/lists/*

# 构建时下载固定 revision 并校验 SHA-256；运行时离线加载，两平台默认打包 medium。
# 置于 COPY . . 之前：模型层只依赖 constants/exceptions/ocr 与已安装的 paddleocr，业务代码改动不会使其失效。
COPY constants.py exceptions.py ./
COPY ocr/ ocr/
COPY tools/prepare_ocr_models.py tools/prepare_ocr_models.py
RUN python tools/prepare_ocr_models.py --tier "${OCR_MODEL_TIER}" && \
    python tools/prepare_ocr_models.py --tier "${OCR_MODEL_TIER}" --verify-only

# 复制项目代码（.dockerignore会自动排除不需要的文件）
COPY . .

# 暴露端口
EXPOSE 8000

# 健康检查
# HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
#    CMD python -c "import requests; requests.get('http://localhost:8000/api/supported-languages', timeout=5)"

# 启动命令
# 使用 uvicorn 启动 FastAPI 应用
# --host 0.0.0.0 使得应用可以在 Docker 容器外被访问
# --port 8000 指定监听端口
# app:app 指的是 app.py 文件中的 FastAPI 实例 app
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]