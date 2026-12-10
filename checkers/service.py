# -*- coding: utf-8 -*-
"""
口述稿检查的编排入口。

负责把解析后的字幕数据转换为检查条目、依次执行规则并汇总报告；
未提供对白字幕时，需要对白的规则会记入报告的跳过列表。
"""

import logging
from pathlib import Path
from typing import List, Optional

import constants
from exceptions import SubtitleConverterError

from .messages import DEFAULT_LANG, normalize_lang, rule_name
from .models import CheckReport, Entry, SEVERITY_ORDER
from .rules import RULES, CheckContext
from .timeparse import parse_time_to_ms

logger = logging.getLogger(__name__)


def parse_subtitle_file(path) -> List[List[str]]:
    """
    按扩展名解析字幕文件，返回统一的 [序号, 开始时间, 结束时间, 文本] 二维列表。

    解析器在此处延迟导入，避免仅使用检查规则时加载 SUP OCR 相关模块。

    :param path: 输入文件路径。
    :return: 解析后的字幕数据。
    :raises SubtitleConverterError: 扩展名不受支持时。
    """
    from parsers.ass_parser import parse_ass_to_srt_structure
    from parsers.srt_parser import parse_srt
    from parsers.xlsx_parser import parse_xlsx

    file_path = Path(path)
    suffix = file_path.suffix.lower()
    if suffix == '.srt':
        return parse_srt(str(file_path))
    if suffix == '.ass':
        return parse_ass_to_srt_structure(str(file_path))
    if suffix == '.xlsx':
        return parse_xlsx(str(file_path))
    raise SubtitleConverterError(constants.MSG_WARNING_UNSUPPORTED_FORMAT)


def build_entries(data) -> List[Entry]:
    """
    把解析结果转换为检查条目，并解析每条的起止时间。

    :param data: 解析后的字幕数据。
    :return: 检查条目列表，位置从 1 开始编号。
    """
    entries = []
    for position, row in enumerate(data or [], start=1):
        values = list(row) + ['', '', '', '']
        index, start, end, text = values[0], values[1], values[2], values[3]
        entries.append(Entry(
            position=position,
            index='' if index is None else str(index),
            start_raw='' if start is None else str(start),
            end_raw='' if end is None else str(end),
            text='' if text is None else str(text),
            start_ms=parse_time_to_ms(start),
            end_ms=parse_time_to_ms(end),
        ))
    return entries


def current_thresholds() -> dict:
    """返回本次检查使用的阈值，供报告摘要展示。"""
    return {
        'cps_min': constants.CHECK_CPS_MIN,
        'cps_max': constants.CHECK_CPS_MAX,
        'gap_ms': constants.NARRATION_GAP_MS,
        'min_duration_ms': constants.NARRATION_MIN_DURATION_MS,
        'max_duration_ms': constants.NARRATION_MAX_DURATION_MS,
        'similarity': constants.CHECK_DIALOGUE_SIMILARITY,
    }


def run_narration_check(narration_data, dialogue_data=None, lang: str = DEFAULT_LANG) -> CheckReport:
    """
    执行口述稿检查。

    :param narration_data: 口述稿解析结果。
    :param dialogue_data: 对白字幕解析结果，缺省时跳过需要对白的规则。
    :param lang: 报告语言，zh-CN 或 en。
    :return: 检查报告。
    """
    lang = normalize_lang(lang)
    entries = build_entries(narration_data)
    dialogue = build_entries(dialogue_data) if dialogue_data is not None else None
    context = CheckContext(entries, dialogue, lang)

    issues = []
    skipped_rules = []
    for rule in RULES:
        if rule.requires_dialogue and dialogue is None:
            skipped_rules.append({'rule_id': rule.rule_id, 'name': rule_name(rule.rule_id, lang)})
            continue
        issues.extend(rule.func(context))

    issues.sort(key=lambda issue: (issue.position, SEVERITY_ORDER.get(issue.severity, 9), issue.rule_id))
    dialogue_ignored = sum(1 for item in dialogue or [] if not item.has_valid_time)
    logger.info('口述稿检查完成：%d 条目，%d 个问题，跳过 %d 条规则', len(entries), len(issues), len(skipped_rules))
    return CheckReport(
        lang=lang,
        entries=entries,
        issues=issues,
        skipped_rules=skipped_rules,
        thresholds=current_thresholds(),
        dialogue_ignored=dialogue_ignored,
    )
