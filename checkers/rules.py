# -*- coding: utf-8 -*-
"""
口述稿检查规则。

每条规则是独立函数，接收检查上下文并产出 Issue 列表。
RULES 注册表登记规则编号、实现函数以及是否需要对白字幕；
后续追加智能检查项时，只需在同一注册表中登记新的规则函数。
"""

import re
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Callable, List, Optional

import constants

from .cps import characters_per_second
from .lexicon import FORBIDDEN_TERMS, TERM_CORRECTIONS
from .messages import message, suggestion
from .models import Entry, Issue, SEVERITY_ERROR, SEVERITY_INFO, SEVERITY_WARNING
from .timeparse import fraction_digits, ms_to_time_text


class CheckContext:
    """规则检查的上下文，包含口述稿条目、可选的对白条目与报告语言。"""

    def __init__(self, entries: List[Entry], dialogue: Optional[List[Entry]], lang: str):
        self.entries = entries
        self.dialogue = dialogue
        self.lang = lang

    def issue(self, entry: Entry, rule_id: str, severity: str, message_key: str = None, **kwargs) -> Issue:
        """
        构造一条问题记录，文案按报告语言渲染。

        :param entry: 问题所在条目。
        :param rule_id: 规则编号。
        :param severity: 严重级别。
        :param message_key: 文案键，缺省时与规则编号相同。
        :param kwargs: 文案模板占位符。
        :return: Issue 实例。
        """
        key = message_key or rule_id
        return Issue(
            rule_id=rule_id,
            severity=severity,
            position=entry.position,
            entry_index=entry.index,
            start=entry.start_raw,
            end=entry.end_raw,
            message=message(key, self.lang, **kwargs),
            suggestion=suggestion(key, self.lang, **kwargs),
        )


# ==================== A 类：时间轴与结构 ====================

def check_a1(ctx: CheckContext) -> List[Issue]:
    """A1 时间码无法解析。"""
    issues = []
    for entry in ctx.entries:
        broken = []
        if entry.start_ms is None:
            broken.append(entry.start_raw or '-')
        if entry.end_ms is None:
            broken.append(entry.end_raw or '-')
        if broken:
            issues.append(ctx.issue(entry, 'A1', SEVERITY_ERROR, raw=' / '.join(broken)))
    return issues


def check_a2(ctx: CheckContext) -> List[Issue]:
    """A2 结束时间早于或等于开始时间。"""
    issues = []
    for entry in ctx.entries:
        if not entry.has_valid_time:
            continue
        if entry.end_ms <= entry.start_ms:
            issues.append(ctx.issue(entry, 'A2', SEVERITY_ERROR, start=entry.start_raw, end=entry.end_raw))
    return issues


def check_a3(ctx: CheckContext) -> List[Issue]:
    """A3 条目乱序：本条开始时间早于上一条开始时间。"""
    issues = []
    previous = None
    for entry in ctx.entries:
        if not entry.has_valid_time:
            continue
        if previous is not None and entry.start_ms < previous.start_ms:
            issues.append(ctx.issue(entry, 'A3', SEVERITY_ERROR, start=entry.start_raw, previous=previous.start_raw))
        previous = entry
    return issues


def check_a4(ctx: CheckContext) -> List[Issue]:
    """A4 相邻条目重叠：本条开始时间早于上一条结束时间。"""
    issues = []
    previous = None
    for entry in ctx.entries:
        if not entry.has_valid_time:
            continue
        if previous is not None and entry.start_ms < previous.end_ms:
            overlap = previous.end_ms - entry.start_ms
            issues.append(ctx.issue(
                entry, 'A4', SEVERITY_ERROR,
                overlap=overlap, limit=ms_to_time_text(previous.end_ms),
            ))
        previous = entry
    return issues


def check_a5(ctx: CheckContext) -> List[Issue]:
    """A5 序号异常：为空、重复或不连续。"""
    issues = []
    seen = {}
    previous_number = None
    for entry in ctx.entries:
        index = entry.index.strip()
        if not index:
            issues.append(ctx.issue(entry, 'A5', SEVERITY_WARNING, message_key='A5_EMPTY'))
            continue
        if index in seen:
            issues.append(ctx.issue(
                entry, 'A5', SEVERITY_WARNING, message_key='A5_DUPLICATE',
                index=index, other=seen[index],
            ))
        else:
            seen[index] = entry.position
        if index.isdigit():
            number = int(index)
            if previous_number is not None and number - previous_number != 1:
                issues.append(ctx.issue(
                    entry, 'A5', SEVERITY_WARNING, message_key='A5_GAP',
                    index=index, previous=previous_number,
                ))
            previous_number = number
    return issues


def check_a6(ctx: CheckContext) -> List[Issue]:
    """A6 时间码精度不统一：少数派精度的条目给出提示。"""
    digits_counter = Counter()
    entry_digits = []
    for entry in ctx.entries:
        candidates = [fraction_digits(entry.start_raw), fraction_digits(entry.end_raw)]
        candidates = [digits for digits in candidates if digits is not None]
        if not candidates:
            continue
        digits = max(candidates)
        entry_digits.append((entry, digits))
        digits_counter[digits] += 1
    if len(digits_counter) <= 1:
        return []
    common = digits_counter.most_common(1)[0][0]
    return [
        ctx.issue(entry, 'A6', SEVERITY_INFO, digits=digits, common=common)
        for entry, digits in entry_digits if digits != common
    ]


# ==================== B 类：内容完整性 ====================

_NON_WORD_PATTERN = re.compile(r'[\s\W_]+', re.UNICODE)
_CJK_CHAR_PATTERN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]')
_HALF_WIDTH_MARKS = ',.?!;:'


def check_b1(ctx: CheckContext) -> List[Issue]:
    """B1 文本为空。"""
    return [ctx.issue(entry, 'B1', SEVERITY_ERROR) for entry in ctx.entries if not entry.text.strip()]


def check_b2(ctx: CheckContext) -> List[Issue]:
    """B2 文本仍是打轴输出的占位符。"""
    placeholders = set(constants.CHECK_PLACEHOLDER_TEXTS)
    return [
        ctx.issue(entry, 'B2', SEVERITY_ERROR, text=entry.text.strip())
        for entry in ctx.entries if entry.text.strip() in placeholders
    ]


def check_b3(ctx: CheckContext) -> List[Issue]:
    """B3 文本仅包含标点或符号。"""
    issues = []
    for entry in ctx.entries:
        text = entry.text.strip()
        if not text:
            continue  # 空文本由 B1 报告
        if not _NON_WORD_PATTERN.sub('', text):
            issues.append(ctx.issue(entry, 'B3', SEVERITY_WARNING))
    return issues


def check_b4(ctx: CheckContext) -> List[Issue]:
    """B4 空白字符异常：首尾空白、全角空格、连续空格。行内换行属于正常排版，不视为问题。"""
    issues = []
    for entry in ctx.entries:
        text = entry.text
        if not text:
            continue
        if text != text.strip():
            issues.append(ctx.issue(entry, 'B4', SEVERITY_INFO, message_key='B4_LEADING_TRAILING'))
        if '\u3000' in text:
            issues.append(ctx.issue(entry, 'B4', SEVERITY_INFO, message_key='B4_FULLWIDTH'))
        if '  ' in text:
            issues.append(ctx.issue(entry, 'B4', SEVERITY_INFO, message_key='B4_DOUBLE_SPACE'))
    return issues


def check_b5(ctx: CheckContext) -> List[Issue]:
    """B5 中英标点混用：中文语境中出现半角标点。"""
    issues = []
    for entry in ctx.entries:
        text = entry.text
        if not text or '://' in text or '@' in text:
            continue  # 链接与邮箱中的半角符号不算混用
        marks = []
        for position, char in enumerate(text):
            if char not in _HALF_WIDTH_MARKS:
                continue
            before = text[position - 1] if position > 0 else ''
            after = text[position + 1] if position + 1 < len(text) else ''
            if char == '.' and before.isdigit() and after.isdigit():
                continue  # 小数点
            if _CJK_CHAR_PATTERN.match(before) or _CJK_CHAR_PATTERN.match(after):
                if char not in marks:
                    marks.append(char)
        if marks:
            issues.append(ctx.issue(entry, 'B5', SEVERITY_WARNING, mark=' '.join(marks)))
    return issues


def check_b6(ctx: CheckContext) -> List[Issue]:
    """B6 命中服务端内置的禁用词，级别由词表决定。"""
    issues = []
    for entry in ctx.entries:
        for word, severity in FORBIDDEN_TERMS.items():
            if not word or word not in entry.text:
                continue
            level = severity if severity in (SEVERITY_ERROR, SEVERITY_WARNING, SEVERITY_INFO) else SEVERITY_WARNING
            issues.append(ctx.issue(entry, 'B6', level, word=word))
    return issues


def check_b7(ctx: CheckContext) -> List[Issue]:
    """B7 术语写法不规范：命中术语表中的常见错写。"""
    issues = []
    for entry in ctx.entries:
        for wrong, right in TERM_CORRECTIONS.items():
            if wrong and wrong in entry.text:
                issues.append(ctx.issue(entry, 'B7', SEVERITY_WARNING, wrong=wrong, right=right))
    return issues


# ==================== C 类：时长与字秒数 ====================

def _seconds_text(millisecond: int) -> str:
    """把毫秒格式化为保留两位小数的秒数文本。"""
    return f'{millisecond / 1000:.2f}'


def check_c1(ctx: CheckContext) -> List[Issue]:
    """C1 单条过短。"""
    issues = []
    for entry in ctx.entries:
        duration = entry.duration_ms
        if duration is None or duration <= 0:
            continue
        if duration < constants.NARRATION_MIN_DURATION_MS:
            issues.append(ctx.issue(
                entry, 'C1', SEVERITY_WARNING,
                duration=_seconds_text(duration),
                limit=_seconds_text(constants.NARRATION_MIN_DURATION_MS),
            ))
    return issues


def check_c2(ctx: CheckContext) -> List[Issue]:
    """C2 单条过长。"""
    issues = []
    for entry in ctx.entries:
        duration = entry.duration_ms
        if duration is None or duration <= 0:
            continue
        if duration > constants.NARRATION_MAX_DURATION_MS:
            issues.append(ctx.issue(
                entry, 'C2', SEVERITY_WARNING,
                duration=_seconds_text(duration),
                limit=_seconds_text(constants.NARRATION_MAX_DURATION_MS),
            ))
    return issues


def check_c3(ctx: CheckContext) -> List[Issue]:
    """C3 字秒数超过上限。"""
    issues = []
    for entry in ctx.entries:
        duration = entry.duration_ms
        if duration is None or duration <= 0:
            continue
        value = characters_per_second(entry.text, duration)
        if value is not None and value > constants.CHECK_CPS_MAX:
            issues.append(ctx.issue(
                entry, 'C3', SEVERITY_WARNING, cps=f'{value:.2f}', limit=constants.CHECK_CPS_MAX,
            ))
    return issues


def check_c4(ctx: CheckContext) -> List[Issue]:
    """C4 字秒数低于下限。"""
    issues = []
    for entry in ctx.entries:
        duration = entry.duration_ms
        if duration is None or duration <= 0:
            continue
        value = characters_per_second(entry.text, duration)
        if value is not None and value < constants.CHECK_CPS_MIN:
            issues.append(ctx.issue(
                entry, 'C4', SEVERITY_INFO, cps=f'{value:.2f}', limit=constants.CHECK_CPS_MIN,
            ))
    return issues


# ==================== D 类：与对白交叉 ====================

def _valid_dialogue(ctx: CheckContext) -> List[Entry]:
    """返回时间码可解析的对白条目。"""
    if not ctx.dialogue:
        return []
    return [item for item in ctx.dialogue if item.has_valid_time]


def _dialogue_label(item: Entry) -> str:
    """对白条目在报告中的标识：优先使用原序号，缺省时使用位置。"""
    return item.index.strip() or str(item.position)


def _overlaps(entry: Entry, dialogue: List[Entry]) -> Optional[tuple]:
    """返回与口述稿重叠最久的对白及重叠时长；不重叠时返回 None。"""
    worst = None
    for item in dialogue:
        if entry.start_ms < item.end_ms and item.start_ms < entry.end_ms:
            overlap = min(entry.end_ms, item.end_ms) - max(entry.start_ms, item.start_ms)
            if worst is None or overlap > worst[0]:
                worst = (overlap, item)
    return worst


def _nearest_gap(entry: Entry, dialogue: List[Entry]) -> Optional[tuple]:
    """返回与口述稿间隔最近的对白及间隔（毫秒）；与对白重叠时返回 None。"""
    best = None
    for item in dialogue:
        gap = max(item.start_ms - entry.end_ms, entry.start_ms - item.end_ms)
        if gap < 0:
            continue  # 重叠由 D1 报告
        if best is None or gap < best[0]:
            best = (gap, item)
    return best


def _available_gaps(dialogue: List[Entry]) -> List[tuple]:
    """
    按打轴规则计算可用的对白空白段。

    片头段从 0 秒开始，中间段两侧各留 NARRATION_GAP_MS 缓冲，
    最后一条对白之后不生成空白段；仅保留达到最短时长的空白段。
    """
    if not dialogue:
        return []
    ordered = sorted(dialogue, key=lambda item: item.start_ms)
    gaps = []
    header_end = ordered[0].start_ms - constants.NARRATION_GAP_MS
    if header_end >= constants.NARRATION_MIN_DURATION_MS:
        gaps.append((0, header_end))
    for current, following in zip(ordered, ordered[1:]):
        start = current.end_ms + constants.NARRATION_GAP_MS
        end = following.start_ms - constants.NARRATION_GAP_MS
        if end - start >= constants.NARRATION_MIN_DURATION_MS:
            gaps.append((start, end))
    return gaps


def check_d1(ctx: CheckContext) -> List[Issue]:
    """D1 口述稿与对白时间重叠。"""
    issues = []
    dialogue = _valid_dialogue(ctx)
    for entry in ctx.entries:
        if not entry.has_valid_time:
            continue
        worst = _overlaps(entry, dialogue)
        if worst:
            overlap, item = worst
            issues.append(ctx.issue(
                entry, 'D1', SEVERITY_ERROR,
                dialogue_index=_dialogue_label(item), overlap=overlap,
                limit=ms_to_time_text(item.end_ms),
            ))
    return issues


def check_d2(ctx: CheckContext) -> List[Issue]:
    """D2 口述稿与对白的间隔不足。"""
    issues = []
    dialogue = _valid_dialogue(ctx)
    for entry in ctx.entries:
        if not entry.has_valid_time:
            continue
        nearest = _nearest_gap(entry, dialogue)
        if nearest and nearest[0] < constants.NARRATION_GAP_MS:
            issues.append(ctx.issue(
                entry, 'D2', SEVERITY_WARNING,
                dialogue_index=_dialogue_label(nearest[1]), gap=nearest[0],
                limit=constants.NARRATION_GAP_MS,
            ))
    return issues


def check_d3(ctx: CheckContext) -> List[Issue]:
    """D3 口述稿未落在任何可用的对白空白段内；已触发 D1 或 D2 的条目不再重复报告。"""
    issues = []
    dialogue = _valid_dialogue(ctx)
    gaps = _available_gaps(dialogue)
    for entry in ctx.entries:
        if not entry.has_valid_time:
            continue
        if _overlaps(entry, dialogue):
            continue  # 已由 D1 报告
        nearest = _nearest_gap(entry, dialogue)
        if nearest and nearest[0] < constants.NARRATION_GAP_MS:
            continue  # 已由 D2 报告
        if any(start <= entry.start_ms and entry.end_ms <= end for start, end in gaps):
            continue
        issues.append(ctx.issue(entry, 'D3', SEVERITY_INFO))
    return issues


def _normalize_text(text: str) -> str:
    """比较文本前去除标点、空白并统一为小写。"""
    return _NON_WORD_PATTERN.sub('', text.lower())


def check_d4(ctx: CheckContext) -> List[Issue]:
    """D4 口述稿文本与对白文本高度相似，疑似复述对白。"""
    if not ctx.dialogue:
        return []
    threshold = constants.CHECK_DIALOGUE_SIMILARITY
    dialogue_pairs = [(item, _normalize_text(item.text)) for item in ctx.dialogue]
    issues = []
    for entry in ctx.entries:
        current = _normalize_text(entry.text)
        if not current:
            continue
        best = None
        for item, other in dialogue_pairs:
            if not other:
                continue
            # 相似度上限受长度比约束，先做预筛避免无意义的逐字比较
            upper_bound = 2 * min(len(current), len(other)) / (len(current) + len(other))
            if upper_bound < threshold:
                continue
            ratio = SequenceMatcher(None, current, other).ratio()
            if ratio >= threshold and (best is None or ratio > best[0]):
                best = (ratio, item)
        if best:
            issues.append(ctx.issue(
                entry, 'D4', SEVERITY_WARNING,
                dialogue_index=_dialogue_label(best[1]), similarity=f'{best[0]:.2f}',
            ))
    return issues


# ==================== 规则注册表 ====================

@dataclass(frozen=True)
class Rule:
    """规则注册项。"""

    rule_id: str                              # 规则编号
    func: Callable[[CheckContext], List[Issue]]  # 规则实现
    requires_dialogue: bool = False           # 是否需要对白字幕


RULES = (
    Rule('A1', check_a1),
    Rule('A2', check_a2),
    Rule('A3', check_a3),
    Rule('A4', check_a4),
    Rule('A5', check_a5),
    Rule('A6', check_a6),
    Rule('B1', check_b1),
    Rule('B2', check_b2),
    Rule('B3', check_b3),
    Rule('B4', check_b4),
    Rule('B5', check_b5),
    Rule('B6', check_b6),
    Rule('B7', check_b7),
    Rule('C1', check_c1),
    Rule('C2', check_c2),
    Rule('C3', check_c3),
    Rule('C4', check_c4),
    Rule('D1', check_d1, requires_dialogue=True),
    Rule('D2', check_d2, requires_dialogue=True),
    Rule('D3', check_d3, requires_dialogue=True),
    Rule('D4', check_d4, requires_dialogue=True),
)
