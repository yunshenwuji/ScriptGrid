# ScriptGrid

English | [中文](../README.md)

![Python Version](https://img.shields.io/badge/Python-3.13-blue.svg)
![Framework](https://img.shields.io/badge/Framework-FastAPI-green.svg)
![Deployment](https://img.shields.io/badge/Deploy-Docker-blue.svg)
![License](https://img.shields.io/badge/License-MIT-brightgreen.svg)

**A lightweight online format conversion tool for audio description creators.**

[**Live Demo**](#-live-demo) | [**Quick Start**](#-quick-start) | [**Deployment Guide**](#-local-deployment--development)

---

## 📖 Project Overview

In audio description creation team collaboration, there is often a need to convert between **subtitle formats (such as .ass, .srt)** and **spreadsheet formats (.xlsx)**. Manual conversion is not only inefficient but also error-prone, affecting the creative workflow.

**ScriptGrid** is a web-based format conversion tool designed to help audio description creators, translators, and team members easily and quickly convert between different formats of descriptive scripts, thereby greatly improving collaborative creation efficiency.

### Core Advantages

- 🌐 **No Installation Required** - Use directly through your browser
- ⚡ **Fast Conversion** - Efficient conversion engine for lightning-fast conversion experience
- 🎯 **Professional Customization** - Designed specifically for audio description creation scenarios
- ♿ **Accessibility Friendly** - Full support for keyboard operation and screen readers
- 🔒 **Privacy Protection** - Uploaded files are used only for conversion and are automatically cleaned up after processing

## ✨ Main Features

### 🔄 Multi-directional File Conversion

- **Subtitle to Spreadsheet**: Convert `.ass` and `.srt` formats to structured `.xlsx` spreadsheets
- **Spreadsheet to Subtitle**: Convert standard format `.xlsx` spreadsheets to `.srt` format
- **Subtitle Format Interchange**: Convert `.ass` format to the more universal `.srt` format
- **SUP PGS Support**: Convert `.sup` format image subtitles to `.srt` or `.xlsx` formats
- **Auto Narration Timing**: Automatically analyzes dialogue subtitle files (SRT/ASS/SUP) to identify gaps without dialogue, generating narration subtitle timeline templates for audio description professionals
- **Narration Check**: Upload a narration script with a timeline (SRT/ASS/XLSX) to check every entry against preset rules and generate a report, with an optional dialogue subtitle for cross-checking

### ⚙️ Intelligent Recognition and Extraction

- Automatically recognize file types and dynamically display available conversion options
- Precisely extract key information such as **sequence number, start time, end time, subtitle content** from subtitle files
- Support for stripping effect tags from `.ass` files, preserving clean text content
- **SUP Image Recognition**: Uses PaddleOCR to recognize text in SUP PGS image subtitles
- **Unified Multilingual OCR**: Supports 50 languages, with no need to specify one during conversion

### 🌐 Modern Web Experience

- **Responsive Design**: Interface adapts to different devices like desktop, tablet, and mobile
- **Intuitive Operation**: Drag and drop file upload, one-click conversion
- **Real-time Feedback**: Conversion progress prompts and result preview

## 🚀 Live Demo

You can directly visit the website below to start using immediately:

**[https://sg.kadaiad.fun:4680/](https://sg.kadaiad.fun:4680/)**

## 🏃 Quick Start

### Usage Steps

1. **Choose a Feature**: The top of the page provides three tabs — Narration Format Conversion, Auto Narration Timing and Narration Check. Switch to the one you need first.
2. **Select File**: Upload the file for that feature (supported formats are listed below); switching tabs resets the selected files and results.
3. **Choose Conversion Type**: Needed only in the conversion tab, which lists the available conversions based on the file format.
4. **Start Processing**: Click the "Start Processing" button.
5. **Get the Result**: Conversion features download the file automatically; Narration Check shows the report on the page and can also download an xlsx report.

### Supported Conversion Types

| Feature tab | Input Format | Output Format | Description |
|-------------|-------------|---------------|-------------|
| Narration Format Conversion | .ass | .srt | ASS subtitle to SRT format |
| Narration Format Conversion | .ass | .xlsx | ASS subtitle to Excel spreadsheet |
| Narration Format Conversion | .srt | .xlsx | SRT subtitle to Excel spreadsheet |
| Narration Format Conversion | .xlsx | .srt | Excel spreadsheet to SRT subtitle |
| Narration Format Conversion | .sup | .srt | SUP PGS subtitle to SRT format |
| Narration Format Conversion | .sup | .xlsx | SUP PGS subtitle to Excel spreadsheet |
| Auto Narration Timing | .srt/.ass/.sup | .srt | Generates narration subtitle with placeholder text |
| Narration Check | .srt/.ass/.xlsx | .xlsx | Generates a check report spreadsheet with annotation columns |

### Auto Narration Timing

**Usage:**
1. Switch to the "Auto Narration Timing" tab
2. Upload dialogue subtitle file (supports SRT/ASS/SUP formats)
3. Click "Start Processing" to generate SRT narration subtitle with placeholder text

**Technical Details:**
- 500ms gap between narration and adjacent dialogue
- Minimum 1-second duration per narration entry, with no maximum limit

### Narration Check

**Usage:**
1. Switch to the "Narration Check" tab
2. Upload a narration script file with a timeline (supports SRT/ASS/XLSX formats), optionally add a dialogue subtitle
3. Click "Start Processing" to view the check report on the page, or download the Excel report with annotation columns

**What is checked:**
- Timeline and structure: unparsable timecodes, end time not later than start time, entries out of order, overlapping adjacent entries, abnormal entry index, inconsistent timecode precision
- Content completeness: empty text, unreplaced placeholder, punctuation-only text, abnormal whitespace, mixed half-width and full-width punctuation, forbidden terms, non-standard term spelling
- Duration and characters per second: entries shorter than 1 second or longer than 30 seconds, and characters per second outside the 3-5.5 range
- Cross-check with dialogue (requires a dialogue subtitle): overlapping dialogue timing, gaps below 500ms, entries outside any available dialogue gap, and text that repeats the dialogue

**Technical Details:**
- Issues are reported as Error, Warning or Info, all listed at once, and never block the check
- The report language follows the interface language; when no dialogue subtitle is provided, the report lists the rules that were not run
- The downloaded report keeps the original four narration columns and appends check result, severity, message, suggestion and rule

## 🛠️ Technical Architecture

This project adopts a modern web architecture with front-end and back-end separation, deployed through Docker containerization.

### Technology Stack

**Backend**
- **Language**: Python 3.13; migration to 3.15 is deferred until the complete ORT/SDK dependency chain is compatible
- **Framework**: [FastAPI](https://fastapi.tiangolo.com/) - High-performance asynchronous web framework
- **Server**: [Uvicorn](https://www.uvicorn.org/) - ASGI server
- **Core Library**: [openpyxl](https://openpyxl.readthedocs.io/) - Excel file processing
- **OCR Recognition**: [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) 3.8 + PaddleX + ONNX Runtime

**Frontend**
- **Foundation**: HTML5, CSS3, JavaScript (ES6+)
- **UI Framework**: [Bootstrap 5](https://getbootstrap.com/) - Responsive interface framework

**Deployment**
- **Containerization**: [Docker](https://www.docker.com/) - One-click deployment and operation

### Project Structure

```
ScriptGrid/
├── app.py                     # FastAPI main program entry
├── conversion_tasks.py        # Task queue, cancellation and temp file lifecycle
├── subtitle_converter.py      # Core conversion logic
├── constants.py               # Global constants definition
├── exceptions.py              # Unified exception handling
├── writers.py                 # File writers
├── pgsreader.py               # SUP PGS file parser
├── imagemaker.py              # Image processing module
├── parsers/                   # Subtitle parsers (ass / srt / sup / xlsx)
├── checkers/                  # Narration check rules, lexicon and bilingual report text
├── ocr/                       # PP-OCRv6 inference runtime and model manifest
├── tools/                     # Model preparation and dependency lock scripts
├── static/                    # Frontend static resources
├── models/                    # Offline PP-OCRv6 models
├── test/                      # Automated tests and format goldens
├── docs/                      # English documentation and PRD
├── Dockerfile                 # Docker build file
├── pyproject.toml             # Python dependency declarations (sole manual source)
├── uv.lock                    # Cross-platform dependency lock with hashes
└── README.md                  # Project documentation
```

## 🏡 Local Deployment & Development

### Environment Requirements

- Python 3.13.18
- uv for Python, virtual environments and dependency locks
- Docker (optional, for containerized deployment)

### Method 1: Direct Python Execution (Development Environment)

1. **Clone Repository**
   ```bash
   git clone https://github.com/yunshenwuji/ScriptGrid.git
   cd ScriptGrid
   ```

2. **Sync locked dependencies (creates the regular project environment)**
   ```powershell
   uv sync --frozen
   .\.venv\Scripts\Activate.ps1
   ```
   `uv sync` creates or reuses `.venv` according to `.python-version` (3.13.18) and installs the dependencies pinned in `uv.lock`. On Linux, activate with `source .venv/bin/activate`.

3. **Prepare offline models**
   ```bash
   python tools/prepare_ocr_models.py --tier medium
   ```
   Windows installs only `onnxruntime-directml` (both CPU and GPU); Linux installs standard `onnxruntime`. Never mix distributions that provide the same module. Both platforms and the low-memory profile default to medium. Use `--verify-only` to validate existing models without downloads. An existing official model directory can be passed with `--source-dir`; pinned SHA-256 validation still applies. Models include Apache-2.0 attribution and license text.

4. **Start Service**
   ```bash
   python -m uvicorn app:app --host 0.0.0.0 --port 8000 --reload
   ```
   
   > The `--reload` parameter makes the service automatically restart after code changes, suitable for development environment

5. **Access Application**
   
   Open your browser and visit `http://127.0.0.1:8000`

### Method 2: Docker Deployment (Production Environment)

1. **Clone Repository**
   ```bash
   git clone https://github.com/yunshenwuji/ScriptGrid.git
   cd ScriptGrid
   ```

2. **Build Docker Image**
   ```bash
   docker build -t scriptgrid:latest .
   ```
   The image always runs CPU inference.

3. **Run Docker Container**
   ```bash
   docker run -d -p 8000:8000 --name scriptgrid-app scriptgrid:latest
   ```
   
   Parameter explanation:
   - `-d`: Run container in background
   - `-p 8000:8000`: Port mapping (host:container)
   - `--name scriptgrid-app`: Container name

4. **Check Running Status**
   ```bash
   docker ps
   ```

5. **Access Application**
   
   Open your browser and visit `http://127.0.0.1:8000`

### OCR deployment and verification

- `pyproject.toml` is the only manually maintained dependency declaration; `uv.lock` is generated by `uv lock` and never edited by hand. After Dependabot updates, regenerate the lock with `uv lock` and run `python tools/lock_dependencies.py --check` to verify declarations and the per-platform runtime exclusivity.
- Default backend: CPU for both local runs and Docker. Both `SCRIPTGRID_OCR_PROFILE=desktop` and `low_memory` default to medium. The low-memory profile retains one worker and its existing thread/cache limits; it does not select a smaller model. Medium declares 50-language coverage.
- Model files live in `models/ppocrv6`, with pinned revisions and hashes in `ocr/model_manifest.json`. Set `SCRIPTGRID_OCR_MODEL_DIR` to change the root. No runtime model downloads occur.
- Docker remains on Python 3.13 and uses uv to sync the Linux dependencies from `uv.lock`. It downloads and verifies the medium model pair by default, matching local deployment. Local model assets retain only medium weights. Runtime is offline; host models are excluded from the build context. The NAS 2 GB limit still requires acceptance with medium; low-memory settings are not a peak-memory guarantee.
- Windows DirectML is included in the regular environment through the Windows markers in `uv.lock`. CPU remains the default; set `SCRIPTGRID_OCR_BACKEND=directml` and restart to use GPU. Both providers share the same installed runtime; there is no external runtime directory or import-path injection. Mixed ORT distributions are rejected before native import.
- Linux uses the standard `onnxruntime` CPU provider only; no Intel GPU plugin or user-space driver is installed, and no GPU device mapping is required. GPU failure falls back to CPU without changing model tier; a native DLL import failure requires environment repair.
- `GET /api/ocr/status` reports initialized sessions, requested/actual backends, fallback reasons and counters without loading models. A listed provider does not prove every operator executes on the GPU.
- Use one Uvicorn worker. Existing queue, cancellation, SSE and download leases remain in place. Pure SUP timeline conversion never initializes OCR.
- Narration check uses `POST /api/check` and `POST /api/check/export` and never enters the OCR task queue.
- Run unit tests with `python -m unittest discover -s test -p "test_*.py"` and existing format goldens with `python test/verify_ocr_cpu.py formats`. This helper now only supports `formats` and `fixtures`, without loading OCR or historical source code. For real OCR, convert the same SUP three times through the page and check the text, timeline and failed-frame prompts. Verification artifacts from explicit runs are stored in the ignored `test/.verification/` directory, and goldens are never modified.

### Stop Service

**Python Method**: Press `Ctrl+C` in terminal

**Docker Method**:
```bash
# Stop container
docker stop scriptgrid-app

# Remove container
docker rm scriptgrid-app
```

## 🤝 Contributing Guide

We welcome community contributions! If you have good ideas or discover issues, please participate through the following ways:

### Report Issues

If you encounter problems during use, please:
1. Search in [GitHub Issues](https://github.com/yunshenwuji/ScriptGrid/issues) to see if there are related issues
2. If not, please create a new Issue with detailed description of the problem and reproduction steps

### Submit Code

1. **Fork** this repository to your GitHub account
2. Create a feature branch: `git checkout -b feature/AmazingFeature`
3. Commit code: `git commit -m 'Add some AmazingFeature'`
4. Push branch: `git push origin feature/AmazingFeature`
5. Submit **Pull Request**

### Development Suggestions

- Before submitting code, please create an Issue to discuss your ideas
- Follow existing code style and naming conventions
- Add corresponding tests for new features
- Update relevant documentation

## 📄 License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

## 💬 Contact Us

- Project Homepage: [https://github.com/yunshenwuji/ScriptGrid](https://github.com/yunshenwuji/ScriptGrid)
- Issue Feedback: [GitHub Issues](https://github.com/yunshenwuji/ScriptGrid/issues)
- Live Demo: [https://sg.kadaiad.fun:4680/](https://sg.kadaiad.fun:4680/)

## 💰 Support the Project

If you like ScriptGrid, donations are welcome  
Scan with Alipay or WeChat to buy me a coffee

<div align="center">
  <img src="../static/PayQrcode.png" alt="Alipay WeChat Payment QR Code" width="200">
</div>

---

⭐ If this project helps you, please give us a star!