"""
OCR 光学字符识别模块
用于 SUP 字幕图像的 PP-OCRv6 统一多语识别及语言参数校验。
"""

from ocr.engine import SupOcrEngine
from ocr.language_detector import validate_language_codes

__all__ = ['SupOcrEngine', 'validate_language_codes']
