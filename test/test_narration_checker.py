# -*- coding: utf-8 -*-
"""口述稿智能检查回归；仅使用标准库与 openpyxl，不加载 OCR 模型。由用户手动运行。"""

import datetime
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import constants
from checkers import build_entries, parse_subtitle_file, run_narration_check
from checkers.cps import characters_per_second, count_syllables
from checkers.rules import RULES
from checkers.timeparse import fraction_digits, ms_to_time_text, parse_time_to_ms
from exceptions import SubtitleConverterError
from writers import write_check_report

from openpyxl import Workbook, load_workbook


def rows(*items):
    """构造解析后的字幕数据。"""
    return [list(item) for item in items]


def rule_ids(report, position=None):
    """返回报告中的规则编号列表，可按条目位置过滤。"""
    return [issue.rule_id for issue in report.issues if position is None or issue.position == position]


def clean_row(index='1', start='00:00:00,000', end='00:00:02,000', text='米老鼠在舞台上挥手'):
    """构造一条完全合规的口述稿条目：时长 2 秒、字秒数 4.5。"""
    return [index, start, end, text]


class TimeParseTests(unittest.TestCase):
    def test_srt_string(self):
        self.assertEqual(parse_time_to_ms('00:00:03,920'), 3920)

    def test_dot_separated_milliseconds(self):
        self.assertEqual(parse_time_to_ms('00:00:03.920'), 3920)

    def test_ass_centiseconds(self):
        self.assertEqual(parse_time_to_ms('0:00:06.40'), 6400)

    def test_without_fraction(self):
        self.assertEqual(parse_time_to_ms('00:00:03'), 3000)

    def test_datetime_objects(self):
        self.assertEqual(parse_time_to_ms(datetime.time(0, 0, 3)), 3000)
        self.assertEqual(parse_time_to_ms(datetime.datetime(1900, 1, 1, 0, 0, 3)), 3000)

    def test_excel_datetime_string(self):
        self.assertEqual(parse_time_to_ms('1900-01-01 00:00:03'), 3000)
        self.assertEqual(parse_time_to_ms('1900-01-01 00:00:03.500'), 3500)

    def test_unparsable_values(self):
        for value in (None, '', 'abc', '00:00', 1.5, True):
            self.assertIsNone(parse_time_to_ms(value), value)

    def test_fraction_digits(self):
        self.assertEqual(fraction_digits('00:00:03,920'), 3)
        self.assertEqual(fraction_digits('00:00:03.40'), 2)
        self.assertEqual(fraction_digits('00:00:03'), 0)
        self.assertIsNone(fraction_digits('abc'))

    def test_ms_to_time_text(self):
        self.assertEqual(ms_to_time_text(3920), '00:00:03,920')


class SyllableTests(unittest.TestCase):
    def test_chinese_characters(self):
        self.assertEqual(count_syllables('你好世界'), 4)

    def test_punctuation_and_spaces_ignored(self):
        self.assertEqual(count_syllables('你好，世界。'), 4)
        self.assertEqual(count_syllables('  '), 0)

    def test_english_words(self):
        self.assertEqual(count_syllables('hello world'), 3)
        self.assertEqual(count_syllables('the'), 1)
        self.assertEqual(count_syllables('table'), 2)
        self.assertEqual(count_syllables('queue'), 1)

    def test_digits_counted_one_by_one(self):
        self.assertEqual(count_syllables('2024年'), 5)

    def test_mixed_language(self):
        self.assertEqual(count_syllables('米老鼠和 Donald Duck'), 7)

    def test_characters_per_second(self):
        self.assertAlmostEqual(characters_per_second('你好世界', 1000), 4.0)
        self.assertIsNone(characters_per_second('你好世界', 0))


class StructureRuleTests(unittest.TestCase):
    def test_a1_unparsable_timecode(self):
        report = run_narration_check(rows(['1', 'abc', '00:00:02,000', '文本']))
        self.assertIn('A1', rule_ids(report))

    def test_a2_end_not_after_start(self):
        report = run_narration_check(rows(['1', '00:00:02,000', '00:00:02,000', '文本']))
        self.assertIn('A2', rule_ids(report))

    def test_a3_out_of_order(self):
        report = run_narration_check(rows(
            ['1', '00:00:05,000', '00:00:06,000', '第一段文本内容'],
            ['2', '00:00:01,000', '00:00:02,000', '第二段文本内容'],
        ))
        self.assertIn('A3', rule_ids(report, position=2))

    def test_a4_overlap(self):
        report = run_narration_check(rows(
            ['1', '00:00:00,000', '00:00:03,000', '第一段文本内容'],
            ['2', '00:00:02,000', '00:00:04,000', '第二段文本内容'],
        ))
        self.assertIn('A4', rule_ids(report, position=2))

    def test_a5_empty_duplicate_and_gap(self):
        report = run_narration_check(rows(
            ['', '00:00:00,000', '00:00:02,000', '第一段文本内容'],
            ['1', '00:00:03,000', '00:00:05,000', '第二段文本内容'],
            ['1', '00:00:06,000', '00:00:08,000', '第三段文本内容'],
            ['5', '00:00:09,000', '00:00:11,000', '第四段文本内容'],
        ))
        self.assertIn('A5', rule_ids(report, position=1))
        self.assertIn('A5', rule_ids(report, position=3))
        self.assertIn('A5', rule_ids(report, position=4))

    def test_a6_inconsistent_precision(self):
        report = run_narration_check(rows(
            clean_row('1', '00:00:00,000', '00:00:02,000'),
            clean_row('2', '00:00:03,000', '00:00:05,000'),
            clean_row('3', '00:00:06.40', '00:00:08.40'),
        ))
        self.assertIn('A6', rule_ids(report, position=3))
        self.assertNotIn('A6', rule_ids(report, position=1))

    def test_clean_entry_has_no_structure_issue(self):
        report = run_narration_check(rows(clean_row()))
        self.assertEqual(rule_ids(report), [])


class ContentRuleTests(unittest.TestCase):
    def test_b1_empty_text(self):
        report = run_narration_check(rows(['1', '00:00:00,000', '00:00:02,000', '   ']))
        self.assertIn('B1', rule_ids(report))

    def test_b2_placeholder(self):
        for placeholder in constants.CHECK_PLACEHOLDER_TEXTS:
            report = run_narration_check(rows(['1', '00:00:00,000', '00:00:02,000', placeholder]))
            self.assertIn('B2', rule_ids(report), placeholder)

    def test_b3_punctuation_only(self):
        report = run_narration_check(rows(['1', '00:00:00,000', '00:00:02,000', '……']))
        self.assertIn('B3', rule_ids(report))

    def test_b4_whitespace(self):
        report = run_narration_check(rows(['1', '00:00:00,000', '00:00:02,000', ' 文本内容 ']))
        self.assertIn('B4', rule_ids(report))

    def test_b4_allows_line_break(self):
        # 口述内容较长时允许手动换行，行内换行不视为问题
        report = run_narration_check(rows(['1', '00:00:00,000', '00:00:02,000', '第一行口述文本\n第二行口述文本']))
        self.assertNotIn('B4', rule_ids(report))

    def test_b5_half_width_punctuation(self):
        report = run_narration_check(rows(['1', '00:00:00,000', '00:00:02,000', '你好,世界']))
        self.assertIn('B5', rule_ids(report))

    def test_b5_skips_decimals_and_links(self):
        report = run_narration_check(rows(['1', '00:00:00,000', '00:00:02,000', '长度3.5米']))
        self.assertNotIn('B5', rule_ids(report))
        report = run_narration_check(rows(['1', '00:00:00,000', '00:00:02,000', '详见 https://example.com']))
        self.assertNotIn('B5', rule_ids(report))

    def test_b6_forbidden_term(self):
        report = run_narration_check(rows(['1', '00:00:00,000', '00:00:02,000', '那个瞎子走过来']))
        self.assertIn('B6', rule_ids(report))

    def test_b7_term_correction(self):
        report = run_narration_check(rows(['1', '00:00:00,000', '00:00:02,000', '迪斯尼乐园出现在画面中']))
        self.assertIn('B7', rule_ids(report))


class DurationRuleTests(unittest.TestCase):
    def test_c1_too_short(self):
        report = run_narration_check(rows(['1', '00:00:00,000', '00:00:00,500', '米老鼠挥手']))
        self.assertIn('C1', rule_ids(report))

    def test_c2_too_long(self):
        report = run_narration_check(rows(['1', '00:00:00,000', '00:00:31,000', '米老鼠挥手']))
        self.assertIn('C2', rule_ids(report))

    def test_c3_cps_above_maximum(self):
        report = run_narration_check(rows(['1', '00:00:00,000', '00:00:02,000', '一二三四五六七八九十甲乙丙丁']))
        self.assertIn('C3', rule_ids(report))

    def test_c4_cps_below_minimum(self):
        report = run_narration_check(rows(['1', '00:00:00,000', '00:00:02,000', '米老']))
        self.assertIn('C4', rule_ids(report))

    def test_cps_within_range(self):
        report = run_narration_check(rows(clean_row()))
        self.assertNotIn('C3', rule_ids(report))
        self.assertNotIn('C4', rule_ids(report))


class DialogueRuleTests(unittest.TestCase):
    def setUp(self):
        self.narration = rows(['1', '00:00:10,000', '00:00:12,000', '米老鼠在舞台上挥手'])

    def test_dialogue_rules_skipped_without_dialogue(self):
        report = run_narration_check(self.narration)
        self.assertEqual([item['rule_id'] for item in report.skipped_rules], ['D1', 'D2', 'D3', 'D4'])
        self.assertEqual([rule_id for rule_id in rule_ids(report) if rule_id.startswith('D')], [])

    def test_d1_overlaps_dialogue(self):
        dialogue = rows(['1', '00:00:11,000', '00:00:13,000', '对白内容'])
        report = run_narration_check(self.narration, dialogue)
        self.assertIn('D1', rule_ids(report))
        self.assertNotIn('D3', rule_ids(report))

    def test_d2_gap_too_small(self):
        dialogue = rows(['1', '00:00:12,200', '00:00:13,000', '对白内容'])
        report = run_narration_check(self.narration, dialogue)
        self.assertIn('D2', rule_ids(report))
        self.assertNotIn('D3', rule_ids(report))

    def test_d3_outside_available_gap(self):
        dialogue = rows(['1', '00:00:01,000', '00:00:05,000', '对白内容'])
        report = run_narration_check(self.narration, dialogue)
        self.assertIn('D3', rule_ids(report))
        self.assertNotIn('D1', rule_ids(report))
        self.assertNotIn('D2', rule_ids(report))

    def test_d4_repeats_dialogue(self):
        dialogue = rows(['1', '00:00:13,000', '00:00:15,000', '今天天气真不错'])
        narration = rows(['1', '00:00:10,000', '00:00:12,000', '今天天气真不错啊'])
        report = run_narration_check(narration, dialogue)
        self.assertIn('D4', rule_ids(report))

    def test_dialogue_with_unparsable_time_is_ignored(self):
        dialogue = rows(['1', 'abc', '00:00:13,000', '对白内容'])
        report = run_narration_check(self.narration, dialogue)
        self.assertEqual(report.dialogue_ignored, 1)
        self.assertNotIn('D1', rule_ids(report))


class ReportTests(unittest.TestCase):
    def test_chinese_labels(self):
        report = run_narration_check(rows(['1', '00:00:00,000', '00:00:02,000', '']), lang='zh-CN')
        payload = report.to_dict()
        self.assertEqual(payload['severity_labels']['error'], '错误')
        self.assertEqual(payload['severity_labels']['warning'], '警告')
        self.assertEqual(payload['severity_labels']['info'], '提示')
        self.assertEqual(payload['issues'][0]['severity_label'], '错误')

    def test_english_labels(self):
        report = run_narration_check(rows(['1', '00:00:00,000', '00:00:02,000', '']), lang='en')
        payload = report.to_dict()
        self.assertEqual(payload['severity_labels']['error'], 'Error')
        self.assertIn('Text is empty', payload['issues'][0]['message'])

    def test_unknown_language_falls_back_to_chinese(self):
        report = run_narration_check(rows(clean_row()), lang='fr')
        self.assertEqual(report.lang, 'zh-CN')

    def test_counts_and_thresholds(self):
        report = run_narration_check(rows(clean_row()))
        payload = report.to_dict()
        self.assertEqual(payload['total_entries'], 1)
        self.assertEqual(payload['counts'], {'error': 0, 'warning': 0, 'info': 0})
        self.assertEqual(payload['thresholds']['cps_min'], constants.CHECK_CPS_MIN)
        self.assertEqual(payload['thresholds']['cps_max'], constants.CHECK_CPS_MAX)
        self.assertEqual(payload['thresholds']['similarity'], constants.CHECK_DIALOGUE_SIMILARITY)

    def test_all_rules_registered(self):
        self.assertEqual(len(RULES), 21)
        self.assertEqual(
            [rule.rule_id for rule in RULES if rule.requires_dialogue],
            ['D1', 'D2', 'D3', 'D4'],
        )

    def test_build_entries_positions(self):
        entries = build_entries(rows(['7', '00:00:01,000', '00:00:02,000', '文本']))
        self.assertEqual(entries[0].position, 1)
        self.assertEqual(entries[0].index, '7')
        self.assertEqual(entries[0].duration_ms, 1000)


class ParseDispatchTests(unittest.TestCase):
    def setUp(self):
        # parse_xlsx 现在会显式关闭工作簿，解析后可直接清理临时目录
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def test_parse_srt(self):
        path = self.root / 'input.srt'
        path.write_text('1\n00:00:01,000 --> 00:00:02,000\n文本\n\n', encoding='utf-8')
        data = parse_subtitle_file(path)
        self.assertEqual(data[0][1], '00:00:01,000')

    def test_parse_xlsx(self):
        path = self.root / 'input.xlsx'
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(constants.EXCEL_HEADERS)
        sheet.append(['1', '00:00:01,000', '00:00:02,000', '文本'])
        workbook.save(path)
        data = parse_subtitle_file(path)
        self.assertEqual(data[0][3], '文本')

    def test_unsupported_extension(self):
        path = self.root / 'input.sup'
        path.write_bytes(b'placeholder')
        with self.assertRaises(SubtitleConverterError):
            parse_subtitle_file(path)


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.report = run_narration_check(rows(
            clean_row(),
            ['2', '00:00:03,000', '00:00:05,000', '请填写口述文本'],
        ))

    def test_chinese_report_structure(self):
        path = self.root / 'report.xlsx'
        write_check_report(self.report, str(path))
        workbook = load_workbook(path)
        self.assertEqual(workbook.sheetnames, ['检查结果', '检查摘要'])

        sheet = workbook['检查结果']
        header = [cell.value for cell in sheet[1]]
        self.assertEqual(header[:4], constants.EXCEL_HEADERS)
        self.assertEqual(header[4:], ['检查结果', '严重级别', '问题说明', '建议修改', '规则编号'])
        self.assertEqual(sheet.cell(row=2, column=5).value, '通过')
        self.assertEqual(sheet.cell(row=3, column=5).value, '需修改')
        self.assertEqual(sheet.cell(row=3, column=6).value, '错误')
        self.assertIn('B2', sheet.cell(row=3, column=9).value)
        self.assertIn('FFC7CE', str(sheet.cell(row=3, column=1).fill.start_color.rgb))

        summary = workbook['检查摘要']
        self.assertEqual(summary.cell(row=1, column=1).value, '口述稿条目数')
        self.assertEqual(summary.cell(row=1, column=2).value, 2)
        # 摘要不再展示阈值模块
        summary_labels = [summary.cell(row=row, column=1).value for row in range(1, summary.max_row + 1)]
        self.assertNotIn('本次使用的阈值', summary_labels)
        self.assertEqual(summary.max_row, 6)

    def test_english_report_structure(self):
        report = run_narration_check(rows(
            clean_row(),
            ['2', '00:00:03,000', '00:00:05,000', '请填写口述文本'],
        ), lang='en')
        path = self.root / 'report_en.xlsx'
        write_check_report(report, str(path))
        workbook = load_workbook(path)
        self.assertEqual(workbook.sheetnames, ['Check Result', 'Check Summary'])
        sheet = workbook['Check Result']
        self.assertEqual(sheet.cell(row=3, column=6).value, 'Error')


if __name__ == '__main__':
    unittest.main()
