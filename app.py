# -*- coding: utf-8 -*-
"""FastAPI 路由；SUP 工作线程和临时文件生命周期由任务管理器负责。"""

import asyncio
from contextlib import asynccontextmanager
import json
import logging
import os
from pathlib import Path
import shutil
import tempfile
import time
import uuid

import anyio
from fastapi import FastAPI, File, Form, UploadFile, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool

import constants
import exceptions
import subtitle_converter
from checkers import run_narration_check
from checkers.service import parse_subtitle_file
from conversion_tasks import TaskManager, TERMINAL_STATUSES
from ocr.runtime import get_runtime_status, get_settings
from ocr.language_detector import validate_language_codes
from writers import write_check_report

logging.basicConfig(level=os.environ.get('SCRIPTGRID_OCR_LOG_LEVEL', constants.OCR_DEFAULT_LOG_LEVEL).upper())
logger = logging.getLogger(__name__)
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / 'static'
TEMPLATES_DIR = BASE_DIR / 'templates'


@asynccontextmanager
async def lifespan(application):
    manager = TaskManager(get_settings())
    manager.start()
    application.state.task_manager = manager
    try:
        yield
    finally:
        await run_in_threadpool(manager.shutdown)


app = FastAPI(
    title='述格 (ScriptGrid) Web API', description='提供字幕文件格式转换的 Web API',
    version='1.0.0', lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware, allow_origins=['*'], allow_credentials=True,
    allow_methods=['*'], allow_headers=['*'], expose_headers=['Content-Disposition', 'X-Task-ID'],
)
if STATIC_DIR.exists():
    app.mount('/static', StaticFiles(directory=STATIC_DIR, html=True), name='static')


class CleanupFileResponse(FileResponse):
    """包括客户端中途断开在内，发送退出后都释放下载租约或临时目录。"""

    def __init__(self, *args, cleanup, **kwargs):
        super().__init__(*args, **kwargs)
        self.cleanup = cleanup

    async def __call__(self, scope, receive, send):
        # 文件由本响应流式发送，避免路径移交后服务器尚未读取文件就被清理。
        if 'http.response.pathsend' in scope.get('extensions', {}):
            scope = dict(scope)
            scope['extensions'] = {key: value for key, value in scope['extensions'].items() if key != 'http.response.pathsend'}
        try:
            await super().__call__(scope, receive, send)
        finally:
            with anyio.CancelScope(shield=True):
                await run_in_threadpool(self.cleanup)


def _remove_temp_dir(directory):
    try:
        shutil.rmtree(directory)
    except FileNotFoundError:
        pass
    except OSError:
        logger.exception('临时目录清理失败：%s', directory)


@app.get('/')
async def read_root():
    for directory in (STATIC_DIR, TEMPLATES_DIR):
        path = directory / 'index.html'
        if path.is_file():
            return FileResponse(path)
    raise HTTPException(status_code=404, detail='前端页面文件未找到。')


@app.get('/favicon.ico', include_in_schema=False)
async def favicon():
    path = STATIC_DIR / 'favicon.ico'
    if not path.is_file():
        raise HTTPException(status_code=404, detail='图标文件未找到。')
    return FileResponse(path)


@app.get('/api/supported-languages')
async def get_supported_languages():
    return {'success': True, 'engine': 'PP-OCRv6', 'language_count': 50,
            'languages': {'zh-CN': constants.SUPPORTED_LANGUAGES, 'en': constants.SUPPORTED_LANGUAGES_EN}}


@app.get('/api/ocr/status')
async def get_ocr_status():
    return await run_in_threadpool(get_runtime_status)


@app.get('/api/progress/{task_id}')
async def get_conversion_progress(task_id: str, request: Request):
    manager = request.app.state.task_manager
    if manager.snapshot(task_id) is None:
        raise HTTPException(status_code=404, detail=constants.MSG_ERROR_TASK_NOT_FOUND)

    async def generate_progress():
        previous = None
        heartbeat_at = time.monotonic()
        changed = asyncio.Event()
        listener = manager.subscribe(asyncio.get_running_loop(), changed)
        try:
            while not await request.is_disconnected():
                # 先清除唤醒信号再获取快照，避免快照与等待之间丢失进度更新。
                changed.clear()
                payload = manager.snapshot(task_id)
                if payload is None:
                    payload = {'status': 'error', 'phase': 'error', 'code': 'task_expired', 'message': constants.MSG_ERROR_TASK_NOT_FOUND}
                serialized = json.dumps(payload, ensure_ascii=False)
                if serialized != previous:
                    yield f'data: {serialized}\n\n'
                    previous = serialized
                    heartbeat_at = time.monotonic()
                elif time.monotonic() - heartbeat_at >= constants.OCR_SSE_HEARTBEAT_SECONDS:
                    yield ': keep-alive\n\n'
                    heartbeat_at = time.monotonic()
                if payload['status'] in TERMINAL_STATUSES:
                    break
                remaining = max(0, constants.OCR_SSE_HEARTBEAT_SECONDS - (time.monotonic() - heartbeat_at))
                try:
                    await asyncio.wait_for(changed.wait(), timeout=remaining)
                except TimeoutError:
                    pass
        finally:
            manager.unsubscribe(listener)

    return StreamingResponse(
        generate_progress(), media_type='text/event-stream',
        headers={'Cache-Control': 'no-cache', 'Connection': 'keep-alive', 'X-Accel-Buffering': 'no'},
    )


@app.post('/api/cancel/{task_id}')
async def cancel_conversion(task_id: str, request: Request):
    payload = await run_in_threadpool(request.app.state.task_manager.cancel, task_id)
    if payload is None:
        raise HTTPException(status_code=404, detail=constants.MSG_ERROR_TASK_NOT_FOUND)
    return payload


@app.get('/api/download/{task_id}')
async def download_converted_file(task_id: str, request: Request):
    manager = request.app.state.task_manager
    try:
        path, filename = manager.acquire_download(task_id)
    except (KeyError, FileNotFoundError):
        raise HTTPException(status_code=404, detail=constants.MSG_ERROR_TASK_NOT_FOUND)
    except ValueError:
        raise HTTPException(status_code=400, detail=constants.MSG_ERROR_TASK_NOT_COMPLETE)
    try:
        return CleanupFileResponse(
            path=path, filename=filename, media_type='application/octet-stream',
            cleanup=lambda: manager.finish_download(task_id),
        )
    except Exception:
        await run_in_threadpool(manager.finish_download, task_id)
        raise


def _save_upload(source, destination):
    with destination.open('wb') as buffer:
        shutil.copyfileobj(source, buffer, length=constants.UPLOAD_COPY_CHUNK_SIZE)


@app.post('/api/convert')
async def convert_subtitle_file(
    request: Request, file: UploadFile = File(...), conversion_type: str = Form(...),
    target_language: str = Form(default='auto'), placeholder_text: str = Form(default='请填写口述文本'),
):
    allowed = {
        'subtitle_to_excel': {'.srt', '.ass'}, 'ass_to_srt': {'.ass'}, 'xlsx_to_srt': {'.xlsx'},
        'sup_to_srt': {'.sup'}, 'sup_to_excel': {'.sup'}, 'auto_narration_timing': {'.srt', '.ass', '.sup'},
    }
    if conversion_type not in allowed:
        raise HTTPException(status_code=400, detail=f'不支持的转换类型：{conversion_type}')
    original = Path(file.filename or 'subtitle')
    extension = original.suffix.lower()
    if extension not in allowed[conversion_type]:
        raise HTTPException(status_code=400, detail=f'该转换类型仅支持 {", ".join(sorted(allowed[conversion_type]))} 文件。')
    if conversion_type in {'sup_to_srt', 'sup_to_excel'}:
        try:
            target_language = validate_language_codes(target_language)[0]
        except exceptions.OcrRecognitionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    directory = Path(tempfile.mkdtemp(prefix='scriptgrid-'))
    owned = False
    try:
        input_path = directory / f'{uuid.uuid4()}{extension}'
        await run_in_threadpool(_save_upload, file.file, input_path)
        output_extension = '.xlsx' if conversion_type in {'subtitle_to_excel', 'sup_to_excel'} else '.srt'
        prefix = 'narration_' if conversion_type == 'auto_narration_timing' else ''
        output_path = directory / f'{prefix}{original.stem}{output_extension}'
        if extension == '.sup':
            try:
                task_id = request.app.state.task_manager.submit(
                    input_path, output_path, conversion_type,
                    target_language=None if target_language == 'auto' else target_language,
                    placeholder_text=placeholder_text,
                )
            except exceptions.TaskQueueFull as exc:
                raise HTTPException(status_code=429, detail=str(exc), headers={'Retry-After': '5'}) from exc
            except RuntimeError as exc:
                raise HTTPException(status_code=503, detail=str(exc)) from exc
            owned = True
            return {'task_id': task_id, 'status': 'queued', 'message': '转换任务已接收，请通过进度接口监听状态'}
        await run_in_threadpool(
            subtitle_converter.convert, str(input_path), str(output_path), conversion_type,
            placeholder_text=placeholder_text,
        )
        if not output_path.is_file():
            raise RuntimeError('转换未生成输出文件')
        response = CleanupFileResponse(
            path=output_path, filename=output_path.name, media_type='application/octet-stream',
            cleanup=lambda: _remove_temp_dir(directory), headers={'X-Task-ID': str(uuid.uuid4())},
        )
        owned = True
        return response
    except HTTPException:
        raise
    except exceptions.SubtitleConverterError as exc:
        raise HTTPException(status_code=400, detail=f'转换失败：{exc}') from exc
    except Exception as exc:
        logger.exception('文件转换请求失败')
        raise HTTPException(status_code=500, detail=f'处理文件时发生错误：{exc}') from exc
    finally:
        with anyio.CancelScope(shield=True):
            try:
                await file.close()
            finally:
                if not owned:
                    await run_in_threadpool(_remove_temp_dir, directory)


async def _save_check_upload(upload, directory):
    """校验扩展名并把检查用的上传文件保存到临时目录。"""
    extension = Path(upload.filename or 'subtitle').suffix.lower()
    if extension not in constants.CHECK_ALLOWED_EXTENSIONS:
        allowed = ', '.join(constants.CHECK_ALLOWED_EXTENSIONS)
        raise HTTPException(status_code=400, detail=f'口述稿检查仅支持 {allowed} 文件。')
    path = directory / f'{uuid.uuid4()}{extension}'
    await run_in_threadpool(_save_upload, upload.file, path)
    return path


def _load_check_inputs(narration_path, dialogue_path):
    """解析口述稿与可选的对白字幕，任一文件解析不出数据时报错。"""
    narration_data = parse_subtitle_file(narration_path)
    if not narration_data:
        raise exceptions.SubtitleConverterError(constants.MSG_WARNING_NO_DATA_PARSED)
    dialogue_data = None
    if dialogue_path is not None:
        dialogue_data = parse_subtitle_file(dialogue_path)
        if not dialogue_data:
            raise exceptions.SubtitleConverterError(constants.MSG_WARNING_NO_DATA_PARSED)
    return narration_data, dialogue_data


async def _prepare_check_inputs(file, dialogue_file, directory):
    """保存上传文件并解析，返回口述稿数据、对白数据与口述稿原始文件名。"""
    narration_path = await _save_check_upload(file, directory)
    dialogue_path = None
    if dialogue_file is not None and dialogue_file.filename:
        dialogue_path = await _save_check_upload(dialogue_file, directory)
    narration_data, dialogue_data = await run_in_threadpool(_load_check_inputs, narration_path, dialogue_path)
    return narration_data, dialogue_data, Path(file.filename or 'narration').stem


async def _close_check_uploads(file, dialogue_file):
    """关闭检查请求的上传文件句柄。"""
    await file.close()
    if dialogue_file is not None:
        await dialogue_file.close()


@app.post('/api/check')
async def check_narration_script(
    file: UploadFile = File(...), dialogue_file: UploadFile | None = File(default=None),
    lang: str = Form(default='zh-CN'),
):
    """检查口述稿并返回结构化报告，供前端页面直接展示。"""
    directory = Path(tempfile.mkdtemp(prefix='scriptgrid-check-'))
    try:
        narration_data, dialogue_data, _ = await _prepare_check_inputs(file, dialogue_file, directory)
        report = await run_in_threadpool(run_narration_check, narration_data, dialogue_data, lang)
        return report.to_dict()
    except HTTPException:
        raise
    except exceptions.SubtitleConverterError as exc:
        raise HTTPException(status_code=400, detail=f'检查失败：{exc}') from exc
    except Exception as exc:
        logger.exception('口述稿检查请求失败')
        raise HTTPException(status_code=500, detail=f'处理文件时发生错误：{exc}') from exc
    finally:
        with anyio.CancelScope(shield=True):
            try:
                await _close_check_uploads(file, dialogue_file)
            finally:
                await run_in_threadpool(_remove_temp_dir, directory)


@app.post('/api/check/export')
async def export_check_report(
    file: UploadFile = File(...), dialogue_file: UploadFile | None = File(default=None),
    lang: str = Form(default='zh-CN'),
):
    """重新执行口述稿检查并把报告写成 .xlsx 文件供下载。"""
    directory = Path(tempfile.mkdtemp(prefix='scriptgrid-check-'))
    owned = False
    try:
        narration_data, dialogue_data, stem = await _prepare_check_inputs(file, dialogue_file, directory)
        report = await run_in_threadpool(run_narration_check, narration_data, dialogue_data, lang)
        output_path = directory / f'check_{stem}.xlsx'
        await run_in_threadpool(write_check_report, report, str(output_path))
        if not output_path.is_file():
            raise RuntimeError('检查未生成报告文件')
        response = CleanupFileResponse(
            path=output_path, filename=output_path.name, media_type='application/octet-stream',
            cleanup=lambda: _remove_temp_dir(directory), headers={'X-Task-ID': str(uuid.uuid4())},
        )
        owned = True
        return response
    except HTTPException:
        raise
    except exceptions.SubtitleConverterError as exc:
        raise HTTPException(status_code=400, detail=f'检查失败：{exc}') from exc
    except Exception as exc:
        logger.exception('检查报告导出请求失败')
        raise HTTPException(status_code=500, detail=f'处理文件时发生错误：{exc}') from exc
    finally:
        with anyio.CancelScope(shield=True):
            try:
                await _close_check_uploads(file, dialogue_file)
            finally:
                if not owned:
                    await run_in_threadpool(_remove_temp_dir, directory)
