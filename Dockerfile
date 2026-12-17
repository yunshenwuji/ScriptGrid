# 述格 (ScriptGrid) Web 应用 - PP-OCRv6 官方 ONNX 模型（CPU 推理）

# 使用官方 Python 3.13 slim 基础镜像
FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /usr/local/bin/uv

# 构建参数：模型档位，默认 medium
ARG OCR_MODEL_TIER=medium

# 设置环境变量
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TZ=Asia/Shanghai \
    SCRIPTGRID_OCR_PROFILE=low_memory \
    SCRIPTGRID_OCR_BACKEND=cpu \
    SCRIPTGRID_OCR_MODEL_TIER=${OCR_MODEL_TIER} \
    PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True \
    UV_PYTHON_DOWNLOADS=0 \
    UV_PROJECT_ENVIRONMENT=/usr/local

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

# 使用 uv 按跨平台锁同步到系统环境，安装后核对声明与运行时互斥关系。
COPY .python-version pyproject.toml uv.lock ./
COPY tools/lock_dependencies.py tools/lock_dependencies.py
RUN uv sync --frozen --no-install-project --no-cache && \
    python tools/lock_dependencies.py --check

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