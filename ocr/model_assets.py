"""固定版本的 PP-OCRv6 模型清单与离线完整性校验。"""

from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path

import constants
from exceptions import OcrRecognitionError

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = Path(__file__).with_name('model_manifest.json')


def manifest():
    return json.loads(MANIFEST_PATH.read_text(encoding='utf-8'))


def model_root():
    return Path(os.environ.get('SCRIPTGRID_OCR_MODEL_DIR', str(ROOT / constants.OCR_MODEL_DIRECTORY))).resolve()


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


@lru_cache(maxsize=32)
def _verify_file(path, size, modified, expected):
    if digest(path) != expected:
        raise OcrRecognitionError(f'模型文件校验失败：{path}。请重新准备匹配的官方模型，不会自动下载或覆盖。')


def resolve_models(tier, directory=None):
    if tier not in {'small', 'medium'}:
        raise OcrRecognitionError('仅支持完整50语种的 small/medium 模型')
    root = model_root() if directory is None else Path(directory).resolve()
    specifications = manifest()['models']
    fingerprint = []
    paths = []
    for kind in ('det', 'rec'):
        name = f'PP-OCRv6_{tier}_{kind}'
        path = root / name
        for filename, expected in specifications[name]['files'].items():
            file = path / filename
            if not file.is_file():
                raise OcrRecognitionError(f'缺少模型文件：{file}。请先运行 tools/prepare_ocr_models.py --tier {tier}')
            info = file.stat()
            _verify_file(str(file), info.st_size, info.st_mtime_ns, expected)
            fingerprint.append((str(file), info.st_size, info.st_mtime_ns, expected))
        paths.append(path)
    return *paths, tuple(fingerprint)
