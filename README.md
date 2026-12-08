# 述格 (ScriptGrid)

[English](docs/README_EN.md) | 中文

![Python Version](https://img.shields.io/badge/Python-3.13-blue.svg)
![Framework](https://img.shields.io/badge/Framework-FastAPI-green.svg)
![Deployment](https://img.shields.io/badge/Deploy-Docker-blue.svg)
![License](https://img.shields.io/badge/License-MIT-brightgreen.svg)

**专为口述影像创作者打造的轻量级在线口述稿格式转换工具。**

[**在线体验 (Live Demo)**](#-在线体验) | [**快速开始**](#-快速开始) | [**部署指南**](#-本地部署与开发)

---

## 📖 项目简介

在口述影像创作团队协作中，经常需要在**字幕格式（如 .ass, .srt）**与**表格格式（.xlsx）**之间进行转换。手动转换不仅效率低下，还容易出错，影响创作流程。

**述格 (ScriptGrid)** 是一个基于 Web 的格式转换工具，旨在帮助口述影像创作者、译者和团队成员轻松、快速地在不同格式的口述稿之间进行转换，从而极大地提升协同创作的效率。

### 核心优势

- 🌐 **无需安装** - 通过浏览器即可直接使用
- ⚡ **快速转换** - 高效的转换引擎，带来极速的转换体验
- 🎯 **专业定制** - 专为口述影像创作场景设计
- ♿ **无障碍友好** - 完整支持键盘操作和屏幕阅读器
- **临时文件管理** - 文件仅用于转换，下载结束后清理；未下载结果按保留时限自动清理

## ✨ 主要功能

### 🔄 多向文件转换

- **字幕转表格**: 将 `.ass` 和 `.srt` 格式转换为结构化的 `.xlsx` 表格
- **表格转字幕**: 将标准格式的 `.xlsx` 表格转换为 `.srt` 格式
- **字幕格式互转**: 将 `.ass` 格式转换为更通用的 `.srt` 格式
- **SUP PGS 支持**: 将 `.sup` 格式的图像字幕转换为 `.srt` 或 `.xlsx` 格式
- **空白口述稿自动打轴**: 基于影片的对白字幕（支持 SRT/ASS/SUP 格式），自动分析出没有对白的空白时间段，为口述影像工作者生成口述稿字幕时间轴模板

### ⚙️ 智能识别与提取

- 自动识别文件类型并动态显示可用的转换选项
- 精确提取字幕文件中的**序号、开始时间、结束时间、字幕内容**等关键信息
- 支持从 `.ass` 文件中剥离特效标签，保留纯净的文本内容
- **SUP 图像识别**: 使用官方 PaddleOCR SDK + PP-OCRv6 ONNX 模型，无需安装 PaddlePaddle 或 PyTorch
- **统一多语言**: 默认使用 medium 官方模型，声明覆盖50语种，无需语言预识别；语言选择不会限制统一模型字符集。越南语重音字符已发现漏识别，完整多语质量仍需验收。

### 🌐 现代 Web 体验

- **响应式设计**: 界面自适应桌面、平板和手机等不同设备
- **直观操作**: 拖拽上传文件，一键完成转换
- **实时反馈**: 转换进度提示和结果预览

## 🚀 在线体验

您可以直接访问下面的网址，立即开始使用：

**[https://sg.kadaiad.fun:4680/](https://sg.kadaiad.fun:4680/)**

## 🏃 快速开始

### 使用步骤

1. **选择文件**: 点击"选择字幕文件"按钮，上传您的文件（支持 .ass, .srt, .xlsx, .sup 格式）
2. **选择转换类型**: 系统会自动识别文件类型并显示可用的转换选项
3. **开始转换**: 点击"开始转换"按钮
4. **下载结果**: 转换完成后，文件会自动下载到您的设备

### 支持的转换类型

| 输入格式 | 输出格式 | 说明 |
|---------|---------|------|
| .ass | .srt | ASS 字幕转 SRT 格式 |
| .ass | .xlsx | ASS 字幕转 Excel 表格 |
| .srt | .xlsx | SRT 字幕转 Excel 表格 |
| .xlsx | .srt | Excel 表格转 SRT 字幕 |
| .sup | .srt | SUP PGS 字幕转 SRT 格式 |
| .sup | .xlsx | SUP PGS 字幕转 Excel 表格 |
| .srt/.ass/.sup | .srt | 空白口述稿自动打轴，生成带占位符的口述稿字幕 |

### 空白口述稿自动打轴

**使用方式：**
1. 上传对白字幕文件（支持 SRT/ASS/SUP 格式）
2. 选择"空白口述稿自动打轴"
3. 自动生成带占位符文本的 SRT 口述稿字幕

**技术细节：**
- 口述稿字幕与前后对白保持 500ms 间隔
- 单条口述稿最短 1 秒，最长不限制。

## 🛠️ 技术架构

本项目采用前后端分离的现代化 Web 架构，通过 Docker 进行容器化部署。

### 技术栈

**后端 (Backend)**
- **语言**: Python 3.13（3.15 等待 ONNX Runtime 与 SDK 完整依赖链兼容）
- **框架**: [FastAPI](https://fastapi.tiangolo.com/) - 高性能异步 Web 框架
- **服务器**: [Uvicorn](https://www.uvicorn.org/) - ASGI 服务器
- **核心库**: [openpyxl](https://openpyxl.readthedocs.io/) - Excel 文件处理
- **OCR 识别**: [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) 3.8 + PaddleX + ONNX Runtime，使用固定版本 PP-OCRv6 模型

**前端 (Frontend)**
- **基础**: HTML5, CSS3, JavaScript (ES6+)
- **UI 框架**: [Bootstrap 5](https://getbootstrap.com/) - 响应式界面框架

**部署 (Deployment)**
- **容器化**: [Docker](https://www.docker.com/) - 一键部署和运行

### 项目结构

```
ScriptGrid/
├── app.py                 # FastAPI 主程序入口
├── constants.py           # 全局常量定义
├── exceptions.py          # 统一异常处理
├── parsers.py            # 字幕文件解析器
├── writers.py            # 文件写入器
├── subtitle_converter.py # 核心转换逻辑
├── pgsreader.py          # SUP PGS 文件解析器
├── imagemaker.py         # 图像处理模块
├── static/               # 静态资源
│   └── index.html        # 前端页面
├── templates/            # 模板文件
├── Dockerfile            # Docker 构建文件
├── requirements.txt      # Python 依赖
└── README.md            # 项目文档
```

## 🏡 本地部署与开发

### 环境要求

- Python 3.13.18（由 `.python-version` 固定），当前验收目标为 Windows x64 / Linux x64；不要直接升级到3.15
- uv（用于管理 Python、正式虚拟环境和平台依赖锁）
- Docker (可选，用于容器化部署)

### 方法一：Python 直接运行 (开发环境)

1. **克隆仓库**
   ```bash
   git clone https://github.com/yunshenwuji/scriptgrid.git
   cd scriptgrid
   ```

2. **创建正式虚拟环境**（无需迁移或复制旧环境）
   ```powershell
   uv venv --python 3.13.18 --managed-python .venv
   .\.venv\Scripts\Activate.ps1
   ```
   Linux 激活命令为 `source .venv/bin/activate`。uv 会按需下载独立 Python，不替换系统 Python；安装依赖不需要在环境内额外安装 pip。

3. **安装锁定依赖并准备离线模型**
   ```bash
   uv pip install --python .venv --require-hashes -r requirements-windows-py313.lock
   uv pip check --python .venv
   python tools/prepare_ocr_models.py --tier medium
   ```
   Linux 使用 `requirements-linux-py313.lock`；两个平台及低内存配置统一默认准备、加载 `medium`。Windows 锁仅安装 `onnxruntime-directml`，同时提供 CPU 与 DirectML；Linux 锁仅安装标准 `onnxruntime`。不要混装这些同名模块发行包，切换发行包时应重建环境。已有模型无需重新下载，可用 `--verify-only` 校验；导入同版本模型可传 `--source-dir <模型目录>`。

   `requirements.txt` 是唯一手工依赖声明源；两份 `.lock` 由 `python tools/lock_dependencies.py` 生成，不手工维护。Dependabot 更新后也须重新生成，执行 `python tools/lock_dependencies.py --check` 并回归验证。模型来源、revision、哈希见 `ocr/model_manifest.json`；模型包附带 Apache-2.0 许可证及归属说明。

4. **启动服务**
   ```bash
   python -m uvicorn app:app --host 0.0.0.0 --port 8000 --reload
   ```
   
   > `--reload` 参数使服务在代码变动后自动重启，适合开发环境

5. **访问应用**
   
   打开浏览器访问 `http://127.0.0.1:8000`

### 方法二：Docker 部署 (生产环境)

1. **克隆仓库** (如果尚未克隆)
   ```bash
   git clone https://github.com/yunshenwuji/scriptgrid.git
   cd scriptgrid
   ```

2. **构建 Docker 镜像**
   ```bash
   docker build -t scriptgrid:latest .
   ```
   默认构建包含 Intel GPU 依赖（官方固定版本驱动 + `onnxruntime-ep-openvino` 哈希锁），并以 `openvino` 后端启动。纯 CPU 镜像使用 `docker build --build-arg ENABLE_INTEL_GPU=0 --build-arg OCR_BACKEND=cpu -t scriptgrid:cpu .`。

3. **运行 Docker 容器**
   ```bash
   docker run -d -p 8000:8000 --device /dev/dri --name scriptgrid-app scriptgrid:latest
   ```
   
   参数说明：
   - `-d`: 后台运行容器
   - `-p 8000:8000`: 端口映射（主机:容器）
   - `--device /dev/dri`: 映射核显设备（默认 `openvino` 后端需要）；未映射时自动回退 CPU，也可用 `-e SCRIPTGRID_OCR_BACKEND=cpu` 强制 CPU
   - `--name scriptgrid-app`: 容器名称

4. **查看运行状态**
   ```bash
   docker ps
   ```

5. **访问应用**
   
   打开浏览器访问 `http://127.0.0.1:8000`

### OCR 资源配置与可选集显加速

本机默认使用 CPU，Docker 默认使用 Intel GPU（`openvino` 插件）；模型为 PP-OCRv6 官方 ONNX 模型，图像缩放交给官方产线，保留置信度阈值和时间轴规则。Windows 基础依赖已包含 DirectML，但需显式启用；Linux 本机运行需额外执行 `python tools/install_ocr_backend.py openvino` 安装插件。GPU 不可用时自动回退 CPU 且不切换模型档位。应用启动时不会安装运行时或下载模型，修改环境变量后需要重启服务。Docker 通过 uv 安装 Linux 平台锁与插件哈希锁，在构建阶段下载并校验指定模型档位，运行阶段离线加载；构建需要访问 Hugging Face 与 Intel 官方发布页。

| 环境变量 | 本机默认值 | Docker 默认值 | 含义 |
|---|---|---|---|
| `SCRIPTGRID_OCR_PROFILE` | `desktop` | `low_memory` | 资源配置方案 |
| `SCRIPTGRID_OCR_BACKEND` | `cpu` | `openvino` | `cpu`、`directml` 或 `openvino` 插件；Docker 默认 `openvino`，无核显时自动回退 `cpu` |
| `SCRIPTGRID_OCR_MODEL_TIER` | `medium` | `medium` | 两平台统一默认档位；其他档位需显式配置并另行准备 |
| `SCRIPTGRID_OCR_MODEL_DIR` | `models/ppocrv6` | `/app/models/ppocrv6` | 可选的模型根目录 |
| `SCRIPTGRID_OCR_INTRA_THREADS` | `4` | `2` | ONNX CPU 算子内线程数 |
| `SCRIPTGRID_OCR_WORKERS` | `1` | 强制 `1` | 后台任务工作线程；本机增大时会增加模型副本 |
| `SCRIPTGRID_OCR_QUEUE_SIZE` | `2` | `2` | 工作线程之外的等待位置；队列满返回 HTTP 429 |
| `SCRIPTGRID_OCR_DEVICE_ID` | `0` | `0` | 可选 GPU 的设备编号 |
| `SCRIPTGRID_OCR_PROGRESS_INTERVAL` | `0.5` | `0.5` | 进度刷新秒数，最小 0.5；阶段和终态立即更新 |
| `SCRIPTGRID_OCR_RESULT_TTL` | `3600` | `3600` | 未下载结果与终态记录的保留秒数 |
| `SCRIPTGRID_OCR_CLEANUP_INTERVAL` | `60` | `60` | 过期资源清理周期，单位秒 |
| `SCRIPTGRID_OCR_IDLE_RELEASE` | `0` | `600` | 空闲后释放模型缓存的秒数；0 表示不释放 |
| `SCRIPTGRID_OCR_LOG_LEVEL` | `INFO` | `INFO` | `DEBUG` 可查看逐帧信息 |

每个工作线程最多保留一个检测模型、一个识别模型和一个统一多语言 Reader；不同语言选择复用同一产线。低内存模式关闭 ONNX CPU arena 与 memory pattern，但默认模型仍为 medium。GPU 回退 CPU 不切换模型档位。Docker 默认只打包 medium 检测与识别模型，本地 `models` 也仅保留该档位的模型文件。NAS 2 GB 限额须按 medium 重新实测，资源配置不等于内存占用保证。

#### 场景一：AMD Ryzen 7 8845HS，本机源码运行

完成新环境依赖及 medium 模型准备后启动：

```powershell
$env:SCRIPTGRID_OCR_PROFILE = "desktop"
$env:SCRIPTGRID_OCR_BACKEND = "cpu"
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

启用 DirectML（Windows x64，需支持 DirectX 12 的显卡驱动）：已随 Windows 平台锁安装，无需单独运行安装器。先停止服务，再切换后端：

```powershell
$env:SCRIPTGRID_OCR_BACKEND = "directml"
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

- CPU 与 DirectML 从同一个 `.venv` 中导入 `onnxruntime-directml`，不再加载项目外置运行时或修改模块搜索路径。
- 不要同时安装标准 `onnxruntime`、`onnxruntime-gpu` 或旧 `onnxruntime-openvino`；检测到混装会明确报错。
- DirectML 使用顺序执行、关闭 memory pattern，并保护同一 Session 的并发调用。
- 设备或模型不兼容时按模型回退至同一运行时的 CPU provider；原生 DLL 无法导入时需修复环境，不能靠切换后端恢复。

#### 场景二：极空间 NAS，Intel N305，最多 2 GB RAM

先验收 CPU 低内存配置：

```bash
docker build -t scriptgrid:ocr-cpu .
docker run -d --name scriptgrid-ocr-cpu -p 8000:8000 --memory=2g --memory-swap=2g scriptgrid:ocr-cpu
```

可选 Intel 核显：在极空间中启用核显直通，确认容器能访问 `/dev/dri`，然后构建带用户态驱动的镜像。

```bash
docker build --build-arg ENABLE_INTEL_GPU=1 -t scriptgrid:ocr-intel .
docker run -d --name scriptgrid-ocr-intel -p 8000:8000 --memory=2g --memory-swap=2g --device=/dev/dri:/dev/dri -e SCRIPTGRID_OCR_BACKEND=openvino scriptgrid:ocr-intel
```

两个示例共用主机端口，切换前先停止占用该端口的容器；也可在极空间界面设置相应内存上限、设备映射和环境变量。

- 通过标准 `onnxruntime` 加 `onnxruntime-ep-openvino` 注册 Plugin EP，枚举并显式选择 Intel GPU、FP32、单流和 LATENCY；不使用旧 `onnxruntime-openvino` 发行包，不启用 FP16/INT8 或自动异构执行。
- Linux 源码环境可在安装基础平台锁后运行 `python tools/install_ocr_backend.py openvino`，由 uv 将固定版本插件装入当前环境；核显驱动须由宿主机提供。
- 默认镜像没有 GPU 插件。GPU 构建会联网下载 `requirements.txt` 中锁定的插件和 Intel 驱动包。该路线尚未完成 N305 实机与2GB容器验收。
- Debian Trixie 仓库没有 `intel-opencl-icd`。可选构建使用 Intel Compute Runtime `26.22.38646.4` 与配套 IGC/GmmLib 官方 deb，并校验 SHA256；最新驱动改为 Ubuntu 26.04 构建，因此这里选择仍面向 Ubuntu 24.04 的配套发行版。安装由 apt 校验依赖，不添加其他发行版软件源。
- 这些驱动包的 Debian/NAS 兼容性和 OpenVINO 的实际峰值内存仍须在目标机验证；可选构建若依赖不满足会明确失败，不伪装成 GPU 安装成功。
- 缺少设备、权限或算子支持，以及可捕获的推理错误会回退 ONNX CPU。若进程被系统 OOM 杀死，无法在进程内回退；2 GB 是验收约束，不是对任意文件的内存保证。
- 不需要集显时使用默认 CPU 镜像即可；已安装 GPU 的镜像也可设置 `SCRIPTGRID_OCR_BACKEND=cpu`。

#### 状态、取消和资源回收

- `GET /api/ocr/status`：查看请求后端、已初始化模型的实际后端、回退原因、配置和累计统计。查询不会加载模型；首次 OCR 前没有实际后端结果属于正常现象。
- SUP 任务排队和运行期间可点击“取消任务”。原生推理不会被强行打断，取消在下一个安全边界生效。
- 离开页面只断开进度连接，不自动取消后台任务。未下载结果默认保留一小时，失败或取消后安排清理临时文件；下载期间文件受租约保护。
- HTTP 接口继续使用 `/api/convert`、`/api/progress/{task_id}`、`/api/download/{task_id}`，新增 `POST /api/cancel/{task_id}`。
- 任务状态仍在当前进程内存中，服务重启后不可恢复。请保持 **一个 Uvicorn worker**；需要更多 OCR 工作线程时仅调整本机的 `SCRIPTGRID_OCR_WORKERS`。
- INFO 日志和完成事件中的 `metrics` 包含分阶段秒数及调用次数。`session_creations` 包括失败的创建尝试；检测/识别推理次数包括后端回退重试，不再进行语言采样。若存在失败帧，界面会提示检查输出完整性。
- 状态中的后端表示 Session 已启用该 provider，不保证每个算子都在 GPU 上执行；实际执行分配需要 profiling 验证。

#### 手工验收

测试均为显式运行，不会在应用启动或转换时自动触发。可在项目目录中运行不加载真实模型的单元测试：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s test -p "test_*.py"
```

可先校验本地模型并运行既有格式回归，再通过页面对同一 SUP 连续转换三次，检查文本、时间轴与失败帧提示。`verify_ocr_cpu.py` 仅保留 `formats`、`fixtures` 两个不加载 OCR 的工具模式，不再提供旧引擎基线或迁移验证。显式运行时的验收产物存入已忽略的 `test/.verification/`，不修改黄金样本。

```powershell
.\.venv\Scripts\python.exe tools/prepare_ocr_models.py --tier medium --verify-only
.\.venv\Scripts\python.exe test/verify_ocr_cpu.py formats
```

设置 `SCRIPTGRID_OCR_PROFILE=low_memory` 可验证低内存资源配置，默认仍使用 medium 模型；设置 `SCRIPTGRID_OCR_BACKEND=directml` 并重启服务可验证可选后端。首次 OCR 后可查询 `/api/ocr/status` 检查 Session 复用和后端回退。真实全片还需人工真值核对，不用旧 OCR 错字逐字一致作为质量标准；本机测试不能替代 N305 容器实测。

浏览器脚本 `test/verify_ocr_browser.js` 使用真实 API，覆盖语言切换、同步下载、无效 SUP、真实 OCR、队列满及取消；默认使用本机 `C:\ScriptGrid` 和端口 `8765`，其他部署请先调整脚本中的路径与地址。需先生成隔离的短 SUP 验收样本并启动本地服务，再用已安装的 `playwright-cli` 显式运行；短样本不覆盖原始输入：

```powershell
.\.venv\Scripts\python.exe test/verify_ocr_cpu.py fixtures
playwright-cli -s=ocr-verification open http://127.0.0.1:8765 --browser=msedge
playwright-cli -s=ocr-verification run-code --filename=C:\ScriptGrid\test\verify_ocr_browser.js
playwright-cli -s=ocr-verification close
```

该脚本使用无头 Edge，不模拟 OCR 成功结果。SSE 验收采用实际关闭客户端连接并重新监听同一任务，确认后台继续处理；不是对所有网络故障重连行为的保证。

实际 OCR 验收还需：

1. 在同一机器上记录新旧引擎及各自依赖，按独立人工真值比较 CER、漏行和阅读顺序；时间轴单独核对，不覆盖黄金样本。
2. 分别记录首次转换、连续第二次转换、自动/手动语言、重复帧、多行和高分辨率字幕的耗时与内存峰值。
3. 检查队列满、排队取消、识别中取消、SSE 重连、下载中断、结果过期和部分帧失败提示。
4. 分别对比 DirectML/OpenVINO 与 CPU 的输出，在 N305 的实际 2 GB 限额下运行代表性长文件；显存、驱动及原生运行时内存同样需要考虑。
5. 可选后端未通过准确率或内存验收时继续使用 CPU，不通过减少字幕帧或改变过滤规则来取得“提速”。

### 停止服务

**Python 方式**: 在终端中按 `Ctrl+C`

**Docker 方式**:
```bash
# 停止容器
docker stop scriptgrid-app

# 删除容器
docker rm scriptgrid-app
```

## 🤝 贡献指南

我们欢迎社区贡献！如果您有好的想法或发现了问题，请通过以下方式参与：

### 报告问题

如果您在使用过程中遇到问题，请：
1. 在 [GitHub Issues](https://github.com/yunshenwuji/scriptgrid/issues) 中搜索是否已有相关问题
2. 如果没有，请创建新的 Issue，详细描述问题和复现步骤

### 提交代码

1. **Fork** 本仓库到您的 GitHub 账号
2. 创建功能分支：`git checkout -b feature/AmazingFeature`
3. 提交代码：`git commit -m 'Add some AmazingFeature'`
4. 推送分支：`git push origin feature/AmazingFeature`
5. 提交 **Pull Request**

### 开发建议

- 在提交代码前，请先创建 Issue 讨论您的想法
- 遵循现有的代码风格和命名规范
- 为新功能添加相应的测试
- 更新相关文档

## 📝 更新日志

### v1.1.0 (Latest)
- ✨ 新增 SUP PGS 字幕格式支持
- ✨ 集成 EasyOCR 技术，支持图像字幕识别
- ✨ 自动语言检测，优化中英文字幕识别
- ✨ 支持 .sup 转 .srt 和 .sup 转 .xlsx 格式

### v1.0.0
- ✨ 支持 .ass/.srt 转 .xlsx 格式
- ✨ 支持 .xlsx 转 .srt 格式
- ✨ 支持 .ass 转 .srt 格式
- 🌐 响应式 Web 界面
- ♿ 无障碍访问支持
- 🐳 Docker 容器化部署

## 📄 许可证

本项目采用 MIT 许可证。详情请见 [LICENSE](LICENSE) 文件。

## 💬 联系我们

- 项目主页: [https://github.com/yunshenwuji/scriptgrid](https://github.com/yunshenwuji/scriptgrid)
- 问题反馈: [GitHub Issues](https://github.com/yunshenwuji/scriptgrid/issues)
- 在线体验: [https://sg.kadaiad.fun:4680/](https://sg.kadaiad.fun:4680/)

## 💰 支持项目

如果喜欢述格，欢迎捐赠  
支付宝或微信扫码请我喝杯咖啡

<div align="center">
  <img src="static/PayQrcode.png" alt="支付宝微信收款二维码" width="200">
</div>

---

⭐ 如果这个项目对您有帮助，请给我们一个星标支持！