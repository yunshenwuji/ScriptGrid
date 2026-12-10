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

在口述影像创作团队协作中，经常需要在**字幕格式（如 .ass、.srt）**与**表格格式（.xlsx）**之间进行转换。手动转换不仅效率低下，还容易出错，影响创作流程。

**述格 (ScriptGrid)** 是一个基于 Web 的格式转换工具，旨在帮助口述影像创作者、译者和团队成员轻松、快速地在不同格式的口述稿之间进行转换，从而极大地提升协同创作的效率。

### 核心优势

- 🌐 **无需安装** - 通过浏览器即可直接使用
- ⚡ **快速转换** - 高效的转换引擎，带来极速的转换体验
- 🎯 **专业定制** - 专为口述影像创作场景设计
- ♿ **无障碍友好** - 完整支持键盘操作和屏幕阅读器
- **隐私安全** - 用户上传的文件仅用于转换，处理完成后会自动清理

## ✨ 主要功能

### 🔄 多向文件转换

- **字幕转表格**: 将 `.ass` 和 `.srt` 格式转换为结构化的 `.xlsx` 表格
- **表格转字幕**: 将标准格式的 `.xlsx` 表格转换为 `.srt` 格式
- **字幕格式互转**: 将 `.ass` 格式转换为更通用的 `.srt` 格式
- **SUP PGS 支持**: 将 `.sup` 格式的图像字幕转换为 `.srt` 或 `.xlsx` 格式
- **空白口述稿自动打轴**: 基于影片的对白字幕（支持 SRT/ASS/SUP 格式），自动分析出没有对白的空白时间段，为口述影像工作者生成口述稿字幕时间轴模板
- **口述稿智能检查**: 上传带时间轴的口述稿（支持 SRT/ASS/XLSX 格式），按预设检查点逐条检查并生成检查报告，可选提供对白字幕做交叉检查

### ⚙️ 智能识别与提取

- 自动识别文件类型并动态显示可用的转换选项
- 精确提取字幕文件中的**序号、开始时间、结束时间、字幕内容**等关键信息
- 支持从 `.ass` 文件中剥离特效标签，保留纯净的文本内容
- **SUP 图像识别**: 使用 PaddleOCR 对 SUP PGS 图像字幕进行识别
- **统一多语言**: 支持 50 种语言，且转换时无需手动指定

### 🌐 现代 Web 体验

- **响应式设计**: 界面自适应桌面、平板和手机等不同设备
- **直观操作**: 拖拽上传文件，一键完成转换
- **实时反馈**: 转换进度提示和结果预览

## 🚀 在线体验

您可以直接访问下面的网址，立即开始使用：

**[https://sg.kadaiad.fun:4680/](https://sg.kadaiad.fun:4680/)**

## 🏃 快速开始

### 使用步骤

1. **选择功能**: 页面顶部提供「口述稿格式转换」「空白口述稿自动打轴」「口述稿智能检查」三个 tab，先切换到需要的功能
2. **选择文件**: 上传对应功能的文件（支持的格式见下表）；切换 tab 会重置已选文件与结果
3. **选择转换类型**: 仅格式转换 tab 需要，系统会根据文件格式自动列出可用转换
4. **开始处理**: 点击“开始处理”按钮
5. **获取结果**: 转换类功能会自动下载文件；口述稿智能检查会在页面展示报告，并可下载 xlsx

### 支持的转换类型

| 功能 tab | 输入格式 | 输出格式 | 说明 |
|---------|---------|---------|------|
| 口述稿格式转换 | .ass | .srt | ASS 字幕转 SRT 格式 |
| 口述稿格式转换 | .ass | .xlsx | ASS 字幕转 Excel 表格 |
| 口述稿格式转换 | .srt | .xlsx | SRT 字幕转 Excel 表格 |
| 口述稿格式转换 | .xlsx | .srt | Excel 表格转 SRT 字幕 |
| 口述稿格式转换 | .sup | .srt | SUP PGS 字幕转 SRT 格式 |
| 口述稿格式转换 | .sup | .xlsx | SUP PGS 字幕转 Excel 表格 |
| 空白口述稿自动打轴 | .srt/.ass/.sup | .srt | 生成带占位符的口述稿字幕 |
| 口述稿智能检查 | .srt/.ass/.xlsx | .xlsx | 输出带批注列的检查报告表格 |

### 空白口述稿自动打轴

**使用方式：**
1. 切换到“空白口述稿自动打轴”tab
2. 上传对白字幕文件（支持 SRT/ASS/SUP 格式）
3. 点击“开始处理”，自动生成带占位符文本的 SRT 口述稿字幕

**技术细节：**
- 口述稿字幕与前后对白保持 500ms 间隔
- 单条口述稿最短 1 秒，最长不限制

### 口述稿智能检查

**使用方式：**
1. 切换到“口述稿智能检查”tab
2. 上传带时间轴的口述稿文件（支持 SRT/ASS/XLSX 格式），可选再上传对白字幕
3. 点击“开始处理”，在页面上查看检查报告，或下载带批注列的 Excel 报告

**检查内容：**
- 时间轴与结构：时间码无法解析、结束时间早于或等于开始时间、条目乱序、相邻条目重叠、序号异常、时间码精度不统一
- 内容完整性：文本为空、占位符未替换、文本仅含标点、空白字符异常、中英标点混用、禁用词、术语写法不规范
- 时长与字秒数：单条短于 1 秒或超过 30 秒、字秒数超出 3–5.5 的范围
- 与对白交叉（需提供对白字幕）：与对白时间重叠、间隔不足 500ms、落在对白空白段之外、文本复述对白

**技术细节：**
- 问题分为错误、警告、提示三级，一次性全部列出，不会中断检查
- 报告语言跟随界面语言；未提供对白字幕时，报告会列出未执行的检查项
- 下载的报告保留口述稿原四列，并追加检查结果、严重级别、问题说明、建议修改与规则编号

## 🛠️ 技术架构

本项目采用前后端分离的现代化 Web 架构，通过 Docker 进行容器化部署。

### 技术栈

**后端 (Backend)**
- **语言**: Python 3.13（3.15 等待 ONNX Runtime 与 SDK 完整依赖链兼容）
- **框架**: [FastAPI](https://fastapi.tiangolo.com/) - 高性能异步 Web 框架
- **服务器**: [Uvicorn](https://www.uvicorn.org/) - ASGI 服务器
- **核心库**: [openpyxl](https://openpyxl.readthedocs.io/) - Excel 文件处理
- **OCR 识别**: [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) 3.8 + PaddleX + ONNX Runtime

**前端 (Frontend)**
- **基础**: HTML5, CSS3, JavaScript (ES6+)
- **UI 框架**: [Bootstrap 5](https://getbootstrap.com/) - 响应式界面框架

**部署 (Deployment)**
- **容器化**: [Docker](https://www.docker.com/) - 一键部署和运行

### 项目结构

```
ScriptGrid/
├── app.py                     # FastAPI 主程序入口
├── conversion_tasks.py        # 任务队列、取消与临时文件生命周期
├── subtitle_converter.py      # 核心转换逻辑
├── constants.py               # 全局常量定义
├── exceptions.py              # 统一异常处理
├── writers.py                 # 文件写入器
├── pgsreader.py               # SUP PGS 文件解析器
├── imagemaker.py              # 图像处理模块
├── parsers/                   # 字幕解析器（ass / srt / sup / xlsx）
├── checkers/                  # 口述稿检查规则、词表与双语报告文案
├── ocr/                       # PP-OCRv6 推理运行时与模型清单
├── tools/                     # 模型准备与依赖锁定脚本
├── static/                    # 前端静态资源
├── models/                    # 离线 PP-OCRv6 模型
├── test/                      # 自动化测试与格式黄金样本
├── docs/                      # 英文文档与 PRD
├── Dockerfile                 # Docker 构建文件
├── requirements.txt           # Python 依赖声明
├── requirements-*-py313.lock  # Windows / Linux 平台哈希锁
└── README.md                  # 项目文档
```

## 🏡 本地部署与开发

### 环境要求

- Python 3.13.18
- uv（用于管理 Python、正式虚拟环境和平台依赖锁）
- Docker（可选，用于容器化部署）

### 方法一：Python 直接运行（开发环境）

1. **克隆仓库**
   ```bash
   git clone https://github.com/yunshenwuji/ScriptGrid.git
   cd ScriptGrid
   ```

2. **创建正式虚拟环境**
   ```powershell
   uv venv --python 3.13.18 --managed-python .venv
   .\.venv\Scripts\Activate.ps1
   ```
   Linux 激活命令为 `source .venv/bin/activate`。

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

### 方法二：Docker 部署（生产环境）

1. **克隆仓库**
   ```bash
   git clone https://github.com/yunshenwuji/ScriptGrid.git
   cd ScriptGrid
   ```

2. **构建 Docker 镜像**
   ```bash
   docker build -t scriptgrid:latest .
   ```
   镜像固定使用 CPU 推理。

3. **运行 Docker 容器**
   ```bash
   docker run -d -p 8000:8000 --name scriptgrid-app scriptgrid:latest
   ```
   
   参数说明：
   - `-d`: 后台运行容器
   - `-p 8000:8000`: 端口映射（主机:容器）
   - `--name scriptgrid-app`: 容器名称

4. **查看运行状态**
   ```bash
   docker ps
   ```

5. **访问应用**
   
   打开浏览器访问 `http://127.0.0.1:8000`

### OCR 资源配置与可选集显加速

本机与 Docker 默认均使用 CPU；模型为 PP-OCRv6 官方 ONNX 模型，图像缩放交给官方产线，保留置信度阈值和时间轴规则。Windows 基础依赖已包含 DirectML，但需显式启用；Linux 仅使用标准 `onnxruntime` 的 CPU 推理。GPU 不可用时自动回退 CPU 且不切换模型档位。应用启动时不会安装运行时或下载模型，修改环境变量后需要重启服务。Docker 通过 uv 安装 Linux 平台锁，在构建阶段下载并校验指定模型档位，运行阶段离线加载；构建需要访问 Hugging Face。

| 环境变量 | 本机默认值 | Docker 默认值 | 含义 |
|---|---|---|---|
| `SCRIPTGRID_OCR_PROFILE` | `desktop` | `low_memory` | 资源配置方案 |
| `SCRIPTGRID_OCR_BACKEND` | `cpu` | `cpu` | `cpu` 或 `directml`；Docker 固定 `cpu`，无 DirectML 时自动回退 `cpu` |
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

#### 状态、取消和资源回收

- `GET /api/ocr/status`：查看请求后端、已初始化模型的实际后端、回退原因、配置和累计统计。查询不会加载模型；首次 OCR 前没有实际后端结果属于正常现象。
- SUP 任务排队和运行期间可点击“取消任务”。原生推理不会被强行打断，取消在下一个安全边界生效。
- 离开页面只断开进度连接，不自动取消后台任务。未下载结果默认保留一小时，失败或取消后安排清理临时文件；下载期间文件受租约保护。
- HTTP 接口继续使用 `/api/convert`、`/api/progress/{task_id}`、`/api/download/{task_id}`，新增 `POST /api/cancel/{task_id}`。口述稿检查使用 `POST /api/check` 与 `POST /api/check/export`，不进入 OCR 任务队列。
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
1. 在 [GitHub Issues](https://github.com/yunshenwuji/ScriptGrid/issues) 中搜索是否已有相关问题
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

## 📄 许可证

本项目采用 MIT 许可证。详情请见 [LICENSE](LICENSE) 文件。

## 💬 联系我们

- 项目主页: [https://github.com/yunshenwuji/ScriptGrid](https://github.com/yunshenwuji/ScriptGrid)
- 问题反馈: [GitHub Issues](https://github.com/yunshenwuji/ScriptGrid/issues)
- 在线体验: [https://sg.kadaiad.fun:4680/](https://sg.kadaiad.fun:4680/)

## 💰 支持项目

如果喜欢述格，欢迎捐赠  
支付宝或微信扫码请我喝杯咖啡

<div align="center">
  <img src="static/PayQrcode.png" alt="支付宝微信收款二维码" width="200">
</div>

---

⭐ 如果这个项目对您有帮助，请给我们一个星标支持！