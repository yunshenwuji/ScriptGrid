"""PP-OCRv6 语言契约；统一多语模型不需要预识别或按语种切换。"""

import constants
from exceptions import OcrRecognitionError


def validate_language_codes(language_codes=None):
    """保留有效旧代码和官方别名；不支持的语言不得静默回退。"""
    if language_codes is None:
        return list(constants.DEFAULT_OCR_LANGUAGES)
    if isinstance(language_codes, str):
        language_codes = [language_codes]
    if not isinstance(language_codes, (list, tuple)) or not language_codes:
        raise OcrRecognitionError('字幕语言必须是有效的语言代码')
    validated = []
    for code in language_codes:
        if not isinstance(code, str):
            raise OcrRecognitionError('字幕语言必须是字符串')
        code = constants.OCR_LANGUAGE_ALIASES.get(code, code)
        if code not in constants.SUPPORTED_LANGUAGES:
            raise OcrRecognitionError(f'PP-OCRv6 不支持语言代码：{code}。请选择支持的50语种或自动多语识别。')
        if code not in validated:
            validated.append(code)
    return validated
