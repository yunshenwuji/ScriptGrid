# -*- coding: utf-8 -*-
"""
检查报告的中英双语文案。

现有 constants.py 中的 MSG_* 为单语中文提示，而检查报告需要跟随前端语言输出，
因此文案集中在本模块，不改动既有常量。
"""

import logging

logger = logging.getLogger(__name__)

SUPPORTED_LANGS = ('zh-CN', 'en')
DEFAULT_LANG = 'zh-CN'

# 严重级别的显示名称
SEVERITY_LABELS = {
    'zh-CN': {'error': '错误', 'warning': '警告', 'info': '提示'},
    'en': {'error': 'Error', 'warning': 'Warning', 'info': 'Info'},
}

# 规则名称，用于摘要中的跳过项说明
RULE_NAMES = {
    'A1': {'zh-CN': '时间码无法解析', 'en': 'Unparsable timecode'},
    'A2': {'zh-CN': '结束时间早于或等于开始时间', 'en': 'End time not later than start time'},
    'A3': {'zh-CN': '条目乱序', 'en': 'Entries out of order'},
    'A4': {'zh-CN': '相邻条目重叠', 'en': 'Adjacent entries overlap'},
    'A5': {'zh-CN': '序号异常', 'en': 'Abnormal entry index'},
    'A6': {'zh-CN': '时间码精度不统一', 'en': 'Inconsistent timecode precision'},
    'B1': {'zh-CN': '文本为空', 'en': 'Empty text'},
    'B2': {'zh-CN': '占位符未替换', 'en': 'Placeholder not replaced'},
    'B3': {'zh-CN': '文本仅含标点', 'en': 'Text contains only punctuation'},
    'B4': {'zh-CN': '空白字符异常', 'en': 'Abnormal whitespace'},
    'B5': {'zh-CN': '中英标点混用', 'en': 'Mixed half-width and full-width punctuation'},
    'B6': {'zh-CN': '命中禁用词', 'en': 'Forbidden term found'},
    'B7': {'zh-CN': '术语写法不规范', 'en': 'Non-standard term spelling'},
    'C1': {'zh-CN': '单条过短', 'en': 'Entry too short'},
    'C2': {'zh-CN': '单条过长', 'en': 'Entry too long'},
    'C3': {'zh-CN': '字秒数超上限', 'en': 'Characters per second above maximum'},
    'C4': {'zh-CN': '字秒数低于下限', 'en': 'Characters per second below minimum'},
    'D1': {'zh-CN': '与对白时间重叠', 'en': 'Overlaps dialogue timing'},
    'D2': {'zh-CN': '与对白间隔不足', 'en': 'Gap to dialogue too small'},
    'D3': {'zh-CN': '落在对白空白段之外', 'en': 'Outside any available dialogue gap'},
    'D4': {'zh-CN': '复述对白', 'en': 'Repeats dialogue text'},
}

# 问题说明模板
MESSAGES = {
    'A1': {
        'zh-CN': '时间码无法解析：{raw}',
        'en': 'Timecode cannot be parsed: {raw}',
    },
    'A2': {
        'zh-CN': '结束时间 {end} 早于或等于开始时间 {start}',
        'en': 'End time {end} is earlier than or equal to start time {start}',
    },
    'A3': {
        'zh-CN': '开始时间 {start} 早于上一条的开始时间 {previous}，条目乱序',
        'en': 'Start time {start} is earlier than the previous entry ({previous}); entries are out of order',
    },
    'A4': {
        'zh-CN': '与上一条重叠 {overlap} 毫秒',
        'en': 'Overlaps the previous entry by {overlap} ms',
    },
    'A5_EMPTY': {
        'zh-CN': '序号为空',
        'en': 'Entry index is empty',
    },
    'A5_DUPLICATE': {
        'zh-CN': '序号 {index} 与第 {other} 条重复',
        'en': 'Index {index} is duplicated with entry {other}',
    },
    'A5_GAP': {
        'zh-CN': '序号 {index} 与上一条序号 {previous} 不连续',
        'en': 'Index {index} is not consecutive with the previous index {previous}',
    },
    'A6': {
        'zh-CN': '时间码小数位数为 {digits} 位，文件内其他位置为 {common} 位',
        'en': 'Timecode uses {digits} fractional digits while {common} is used elsewhere in the file',
    },
    'B1': {
        'zh-CN': '字幕内容为空',
        'en': 'Text is empty',
    },
    'B2': {
        'zh-CN': '文本仍是占位符「{text}」',
        'en': 'Text is still the placeholder "{text}"',
    },
    'B3': {
        'zh-CN': '文本仅包含标点或符号',
        'en': 'Text contains only punctuation or symbols',
    },
    'B4_LEADING_TRAILING': {
        'zh-CN': '文本首尾存在多余空白',
        'en': 'Text has leading or trailing whitespace',
    },
    'B4_FULLWIDTH': {
        'zh-CN': '文本包含全角空格',
        'en': 'Text contains a full-width space',
    },
    'B4_DOUBLE_SPACE': {
        'zh-CN': '文本包含连续的半角空格',
        'en': 'Text contains consecutive spaces',
    },
    'B5': {
        'zh-CN': '中文语境中出现半角标点「{mark}」',
        'en': 'Half-width punctuation "{mark}" appears in Chinese text',
    },
    'B6': {
        'zh-CN': '命中禁用词「{word}」',
        'en': 'Contains the forbidden term "{word}"',
    },
    'B7': {
        'zh-CN': '术语「{wrong}」建议写作「{right}」',
        'en': 'The term "{wrong}" should be written as "{right}"',
    },
    'C1': {
        'zh-CN': '时长 {duration} 秒，低于最短时长 {limit} 秒',
        'en': 'Duration {duration}s is shorter than the minimum {limit}s',
    },
    'C2': {
        'zh-CN': '时长 {duration} 秒，超过最长时长 {limit} 秒',
        'en': 'Duration {duration}s exceeds the maximum {limit}s',
    },
    'C3': {
        'zh-CN': '字秒数 {cps}，超过上限 {limit}',
        'en': 'Characters per second {cps} exceeds the maximum {limit}',
    },
    'C4': {
        'zh-CN': '字秒数 {cps}，低于下限 {limit}',
        'en': 'Characters per second {cps} is below the minimum {limit}',
    },
    'D1': {
        'zh-CN': '与第 {dialogue_index} 条对白重叠 {overlap} 毫秒',
        'en': 'Overlaps dialogue entry {dialogue_index} by {overlap} ms',
    },
    'D2': {
        'zh-CN': '与第 {dialogue_index} 条对白的间隔仅 {gap} 毫秒，低于要求的 {limit} 毫秒',
        'en': 'Only {gap} ms from dialogue entry {dialogue_index}, below the required {limit} ms',
    },
    'D3': {
        'zh-CN': '未落在任何可用的对白空白段内',
        'en': 'Does not fall within any available gap between dialogue entries',
    },
    'D4': {
        'zh-CN': '与第 {dialogue_index} 条对白的文本相似度为 {similarity}，可能复述对白',
        'en': 'Text is {similarity} similar to dialogue entry {dialogue_index} and may repeat it',
    },
}

# 建议修改模板
SUGGESTIONS = {
    'A1': {
        'zh-CN': '请改为 HH:MM:SS,mmm 格式，例如 00:00:03,920。',
        'en': 'Use the HH:MM:SS,mmm format, for example 00:00:03,920.',
    },
    'A2': {
        'zh-CN': '请把结束时间调整到开始时间之后。',
        'en': 'Move the end time after the start time.',
    },
    'A3': {
        'zh-CN': '请按时间先后重新排列条目。',
        'en': 'Sort the entries by time.',
    },
    'A4': {
        'zh-CN': '请把本条开始时间调整到 {limit} 之后。',
        'en': 'Move the start time to after {limit}.',
    },
    'A5_EMPTY': {
        'zh-CN': '请补充序号。',
        'en': 'Fill in the index.',
    },
    'A5_DUPLICATE': {
        'zh-CN': '请改为不重复的序号。',
        'en': 'Use a unique index.',
    },
    'A5_GAP': {
        'zh-CN': '建议按顺序连续编号。',
        'en': 'Number the entries consecutively.',
    },
    'A6': {
        'zh-CN': '建议统一为 {common} 位小数。',
        'en': 'Use {common} fractional digits consistently.',
    },
    'B1': {
        'zh-CN': '请填写口述文本。',
        'en': 'Fill in the narration text.',
    },
    'B2': {
        'zh-CN': '请把占位符替换为实际的口述文本。',
        'en': 'Replace the placeholder with the actual narration text.',
    },
    'B3': {
        'zh-CN': '请补充实际内容。',
        'en': 'Add actual content.',
    },
    'B4_LEADING_TRAILING': {
        'zh-CN': '请删除首尾空白。',
        'en': 'Remove the leading and trailing whitespace.',
    },
    'B4_FULLWIDTH': {
        'zh-CN': '请把全角空格替换为半角空格或删除。',
        'en': 'Replace the full-width space with a normal space or remove it.',
    },
    'B4_DOUBLE_SPACE': {
        'zh-CN': '请把连续空格合并为一个。',
        'en': 'Collapse consecutive spaces into one.',
    },
    'B5': {
        'zh-CN': '建议改为对应的全角标点。',
        'en': 'Use the corresponding full-width punctuation instead.',
    },
    'B6': {
        'zh-CN': '请删除或替换该词。',
        'en': 'Remove or replace this term.',
    },
    'B7': {
        'zh-CN': '请改为「{right}」。',
        'en': 'Change it to "{right}".',
    },
    'C1': {
        'zh-CN': '可与相邻条目合并，或延长时长。',
        'en': 'Merge with a neighbouring entry or extend the duration.',
    },
    'C2': {
        'zh-CN': '建议拆分为多条。',
        'en': 'Split it into several entries.',
    },
    'C3': {
        'zh-CN': '请精简文本或延长时长。',
        'en': 'Shorten the text or extend the duration.',
    },
    'C4': {
        'zh-CN': '可补充描述或缩短时长。',
        'en': 'Add more description or shorten the duration.',
    },
    'D1': {
        'zh-CN': '请把时间调整到 {limit} 之后，或提前到该对白开始之前。',
        'en': 'Move it after {limit}, or before that dialogue entry starts.',
    },
    'D2': {
        'zh-CN': '请至少留出 {limit} 毫秒间隔。',
        'en': 'Leave at least {limit} ms.',
    },
    'D3': {
        'zh-CN': '该条位于片尾或超出可用空白段，请确认是否保留。',
        'en': 'It sits after the last dialogue entry or outside the available gaps; confirm whether to keep it.',
    },
    'D4': {
        'zh-CN': '请确认是否与对白内容重复。',
        'en': 'Check whether it duplicates the dialogue.',
    },
}

# xlsx 报告的表名、列名与摘要标签
REPORT_LABELS = {
    'zh-CN': {
        'sheet_result': '检查结果',
        'sheet_summary': '检查摘要',
        'column_result': '检查结果',
        'column_severity': '严重级别',
        'column_message': '问题说明',
        'column_suggestion': '建议修改',
        'column_rule': '规则编号',
        'result_pass': '通过',
        'result_need_fix': '需修改',
        'summary_total': '口述稿条目数',
        'summary_error': '错误数',
        'summary_warning': '警告数',
        'summary_info': '提示数',
        'summary_skipped': '未执行的检查项（未提供对白字幕）',
        'summary_none': '无',
        'summary_dialogue_ignored': '对白中时间码无法解析的条目数（已忽略）',
    },
    'en': {
        'sheet_result': 'Check Result',
        'sheet_summary': 'Check Summary',
        'column_result': 'Check Result',
        'column_severity': 'Severity',
        'column_message': 'Message',
        'column_suggestion': 'Suggestion',
        'column_rule': 'Rule',
        'result_pass': 'Pass',
        'result_need_fix': 'Needs Fix',
        'summary_total': 'Narration entries',
        'summary_error': 'Errors',
        'summary_warning': 'Warnings',
        'summary_info': 'Infos',
        'summary_skipped': 'Rules not run (no dialogue subtitle provided)',
        'summary_none': 'None',
        'summary_dialogue_ignored': 'Dialogue entries ignored due to unparsable timecode',
    },
}


def normalize_lang(lang) -> str:
    """把请求语言归一化为受支持的语言代码，未知语言回退为中文。"""
    return lang if lang in SUPPORTED_LANGS else DEFAULT_LANG


def _pick(table: dict, key: str, lang: str) -> str:
    """从双语文案表中取出模板，缺失时回退到中文。"""
    entry = table.get(key, {})
    return entry.get(lang) or entry.get(DEFAULT_LANG, '')


def _render(table: dict, key: str, lang: str, **kwargs) -> str:
    """渲染模板；占位符缺失时记录警告并返回原始模板，避免检查流程中断。"""
    template = _pick(table, key, lang)
    try:
        return template.format(**kwargs)
    except (KeyError, IndexError):
        logger.warning('文案模板占位符缺失：%s', key)
        return template


def message(key: str, lang: str, **kwargs) -> str:
    """渲染问题说明。"""
    return _render(MESSAGES, key, lang, **kwargs)


def suggestion(key: str, lang: str, **kwargs) -> str:
    """渲染建议修改。"""
    return _render(SUGGESTIONS, key, lang, **kwargs)


def rule_name(rule_id: str, lang: str) -> str:
    """返回规则名称。"""
    return _pick(RULE_NAMES, rule_id, lang)


def severity_label(severity: str, lang: str) -> str:
    """返回严重级别的显示名称。"""
    return SEVERITY_LABELS.get(lang, SEVERITY_LABELS[DEFAULT_LANG]).get(severity, severity)


def report_label(key: str, lang: str) -> str:
    """返回 xlsx 报告中的表名、列名或摘要标签。"""
    return REPORT_LABELS.get(lang, REPORT_LABELS[DEFAULT_LANG]).get(key, key)
