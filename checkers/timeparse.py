# -*- coding: utf-8 -*-
"""
时间码解析工具。

口述稿与对白字幕可能来自 SRT、ASS 或 Excel，时间码形态差异较大：
SRT 用逗号分隔毫秒，ASS 用点分隔厘秒，Excel 还可能把时间存成日期时间类型。
这里统一解析为毫秒整数，解析失败返回 None，由 A1 规则报告。
"""

import datetime
import re

# 允许可选的日期前缀（Excel 日期时间被 str() 转换后的形态，如 1900-01-01 00:00:03）
_TIME_PATTERN = re.compile(
    r'^\s*(?:(?P<date>\d{4}-\d{2}-\d{2})[ T])?'
    r'(?P<hour>\d{1,3}):(?P<minute>\d{1,2}):(?P<second>\d{1,2})'
    r'(?:[.,](?P<fraction>\d{1,6}))?\s*$'
)


def _to_ms(hour: int, minute: int, second: int, millisecond: int) -> int:
    """把时分秒与毫秒换算为毫秒整数。"""
    return ((hour * 60 + minute) * 60 + second) * 1000 + millisecond


def parse_time_to_ms(value):
    """
    把时间码解析为毫秒整数。

    支持 SRT 字符串、点号分隔的毫秒/厘秒、缺省毫秒的写法，
    以及 datetime.time / datetime.datetime / datetime.timedelta。
    无法解析时返回 None，不抛异常。

    :param value: 原始时间值。
    :return: 毫秒整数或 None。
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, datetime.datetime):
        return _to_ms(value.hour, value.minute, value.second, value.microsecond // 1000)
    if isinstance(value, datetime.time):
        return _to_ms(value.hour, value.minute, value.second, value.microsecond // 1000)
    if isinstance(value, datetime.timedelta):
        return int(round(value.total_seconds() * 1000))
    if isinstance(value, (int, float)):
        # Excel 中以数值存储的时间语义不明确（天数或秒），保守拒绝
        return None

    match = _TIME_PATTERN.match(str(value))
    if not match:
        return None
    fraction = match.group('fraction') or ''
    # 与 ASS 解析保持一致：不足三位时右侧补零，超出三位时截断
    millisecond = int(fraction[:3].ljust(3, '0')) if fraction else 0
    return _to_ms(
        int(match.group('hour')), int(match.group('minute')), int(match.group('second')), millisecond
    )


def fraction_digits(value):
    """
    返回时间码的小数位数，用于判断同一文件内精度是否统一。

    :param value: 原始时间值。
    :return: 小数位数；无小数返回 0；无法识别返回 None。
    """
    if not isinstance(value, str):
        return None
    match = _TIME_PATTERN.match(value)
    if not match:
        return None
    fraction = match.group('fraction')
    return len(fraction) if fraction else 0


def ms_to_time_text(ms: int) -> str:
    """把毫秒整数转换为 SRT 时间字符串 HH:MM:SS,mmm。"""
    millisecond = ms % 1000
    total_seconds = ms // 1000
    second = total_seconds % 60
    minute = (total_seconds // 60) % 60
    hour = total_seconds // 3600
    return f'{hour:02d}:{minute:02d}:{second:02d},{millisecond:03d}'
