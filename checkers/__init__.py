# -*- coding: utf-8 -*-
"""
口述稿智能检查模块。

对外暴露检查入口与报告数据结构，规则实现与文案位于子模块中。
"""

from .models import CheckReport, Entry, Issue
from .service import build_entries, parse_subtitle_file, run_narration_check

__all__ = [
    'CheckReport',
    'Entry',
    'Issue',
    'build_entries',
    'parse_subtitle_file',
    'run_narration_check',
]
