# -*- coding: utf-8 -*-
"""
检查报告的数据结构定义。

口述稿与对白字幕在进入规则检查前统一转换为 Entry，
规则产出的问题统一为 Issue，最终汇总为 CheckReport。
"""

from dataclasses import dataclass, field
from typing import List, Optional

# 严重级别：error 必须修改 / warning 建议修改 / info 仅提示
SEVERITY_ERROR = 'error'
SEVERITY_WARNING = 'warning'
SEVERITY_INFO = 'info'
# 同一条目存在多条问题时，按该顺序取最高级别
SEVERITY_ORDER = {SEVERITY_ERROR: 0, SEVERITY_WARNING: 1, SEVERITY_INFO: 2}


@dataclass
class Entry:
    """单条口述稿或对白字幕条目。"""

    position: int                      # 条目位置（从 1 开始）
    index: str                         # 原文件中的序号列取值
    start_raw: str                     # 原始开始时间文本
    end_raw: str                       # 原始结束时间文本
    text: str                          # 字幕内容
    start_ms: Optional[int] = None     # 解析后的开始时间（毫秒），无法解析为 None
    end_ms: Optional[int] = None       # 解析后的结束时间（毫秒），无法解析为 None

    @property
    def duration_ms(self) -> Optional[int]:
        """持续时间（毫秒）；任一时间无法解析时返回 None。"""
        if self.start_ms is None or self.end_ms is None:
            return None
        return self.end_ms - self.start_ms

    @property
    def has_valid_time(self) -> bool:
        """起止时间是否均已成功解析。"""
        return self.start_ms is not None and self.end_ms is not None


@dataclass
class Issue:
    """规则检查产出的单条问题。"""

    rule_id: str        # 规则编号，如 A1 / D4
    severity: str       # 严重级别，取值见 SEVERITY_*
    position: int       # 问题所在条目位置（从 1 开始）
    entry_index: str    # 问题所在条目的原序号
    start: str          # 原始开始时间文本
    end: str            # 原始结束时间文本
    message: str        # 问题说明（已按报告语言渲染）
    suggestion: str = ''  # 建议修改（已按报告语言渲染）

    def to_dict(self) -> dict:
        """转换为可 JSON 序列化的字典。"""
        return {
            'rule_id': self.rule_id,
            'severity': self.severity,
            'position': self.position,
            'entry_index': self.entry_index,
            'start': self.start,
            'end': self.end,
            'message': self.message,
            'suggestion': self.suggestion,
        }


@dataclass
class CheckReport:
    """一次检查的完整结果。"""

    lang: str                                      # 报告语言
    entries: List[Entry] = field(default_factory=list)          # 口述稿条目
    issues: List[Issue] = field(default_factory=list)            # 全部问题
    skipped_rules: List[dict] = field(default_factory=list)      # 未执行的规则（含名称）
    thresholds: dict = field(default_factory=dict)               # 本次使用的阈值
    dialogue_ignored: int = 0                    # 对白中时间码无法解析而被忽略的条目数

    def counts(self) -> dict:
        """统计各级别问题数量。"""
        result = {SEVERITY_ERROR: 0, SEVERITY_WARNING: 0, SEVERITY_INFO: 0}
        for issue in self.issues:
            result[issue.severity] = result.get(issue.severity, 0) + 1
        return result

    def issues_of(self, position: int) -> List[Issue]:
        """返回指定条目位置上的全部问题。"""
        return [issue for issue in self.issues if issue.position == position]

    def to_dict(self) -> dict:
        """转换为可 JSON 序列化的字典，供前端渲染。"""
        from .messages import severity_label  # 延迟导入，避免数据结构依赖文案模块

        counts = self.counts()
        return {
            'lang': self.lang,
            'total_entries': len(self.entries),
            'counts': counts,
            'severity_labels': {
                severity: severity_label(severity, self.lang)
                for severity in (SEVERITY_ERROR, SEVERITY_WARNING, SEVERITY_INFO)
            },
            'issues': [
                {**issue.to_dict(), 'severity_label': severity_label(issue.severity, self.lang)}
                for issue in self.issues
            ],
            'skipped_rules': self.skipped_rules,
            'thresholds': self.thresholds,
            'dialogue_ignored': self.dialogue_ignored,
        }
