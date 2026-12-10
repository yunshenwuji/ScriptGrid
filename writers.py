"""
文件写入模块
负责将内部数据结构写入 .xlsx 或 .srt 文件。
"""

import os
from openpyxl import Workbook
from openpyxl.styles import Alignment, PatternFill
from openpyxl.utils import get_column_letter
from exceptions import WriteError
import constants

# 从 parsers 包导入 parse_xlsx 以保持向后兼容
from parsers import parse_xlsx

def write_to_excel(data, output_path):
    """
    将提取的数据写入一个 .xlsx 文件。
    :param data: 包含所有字幕信息的二维列表。
    :param output_path: 输出的 .xlsx 文件的完整路径。
    :raises WriteError: 当写入过程出错时。
    """
    try:
        wb = Workbook() # 创建一个新的Excel工作簿
        ws = wb.active  # 获取当前活动的工作表
        ws.title = constants.EXCEL_SHEET_NAME # 根据常量设置工作表名称

        # 写入表头
        ws.append(constants.EXCEL_HEADERS) # append 方法可以直接写入一行

        # 遍历数据，将每一行字幕写入Excel工作表
        for row_data in data:
            ws.append(row_data)

        # 保存工作簿到指定的路径，如果文件已存在则会覆盖
        wb.save(output_path)
    except Exception as e:
        raise WriteError(f"写入 Excel 文件 '{output_path}' 时出错: {e}") from e


def write_to_srt(data, output_path):
    """
    将提取的数据写入一个 .srt 文件。
    :param data: 包含所有字幕信息的二维列表。格式: [序号, 开始时间, 结束时间, 字幕内容]
    :param output_path: 输出的 .srt 文件的完整路径。
    :raises WriteError: 当写入过程出错时。
    """
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            for i, entry in enumerate(data):
                index, start_time, end_time, text = entry
                # SRT格式要求：序号、时间码、文本、空行
                f.write(f"{index}\n")
                f.write(f"{start_time} --> {end_time}\n")
                f.write(f"{text}\n")
                f.write("\n") # 块之间的空行
    except Exception as e:
        raise WriteError(f"写入 SRT 文件 '{output_path}' 时出错: {e}") from e


# 检查结果行的底色：错误红、警告黄、提示浅灰
CHECK_ROW_FILLS = {
    'error': PatternFill(start_color='FFC7CE', end_color='FFC7CE', fill_type='solid'),
    'warning': PatternFill(start_color='FFEB9C', end_color='FFEB9C', fill_type='solid'),
    'info': PatternFill(start_color='F2F2F2', end_color='F2F2F2', fill_type='solid'),
}

# 检查报告各列的宽度
CHECK_COLUMN_WIDTHS = (8, 14, 14, 50, 10, 10, 42, 42, 12)


def write_check_report(report, output_path):
    """
    将口述稿检查报告写入 .xlsx 文件。

    主表保留口述稿原有四列，并追加检查结果、严重级别、问题说明、建议修改与规则编号；
    摘要表记录条目数、各级别问题数量、未执行的检查项与被忽略的对白条目数。

    :param report: checkers.models.CheckReport 实例。
    :param output_path: 输出的 .xlsx 文件的完整路径。
    :raises WriteError: 当写入过程出错时。
    """
    from checkers.messages import report_label, severity_label
    from checkers.models import SEVERITY_ORDER

    lang = report.lang
    try:
        wb = Workbook()
        ws = wb.active
        ws.title = report_label('sheet_result', lang)
        headers = constants.EXCEL_HEADERS + [
            report_label('column_result', lang),
            report_label('column_severity', lang),
            report_label('column_message', lang),
            report_label('column_suggestion', lang),
            report_label('column_rule', lang),
        ]
        ws.append(headers)

        for entry in report.entries:
            issues = report.issues_of(entry.position)
            if issues:
                top = min(issues, key=lambda issue: SEVERITY_ORDER.get(issue.severity, 9))
                result = report_label('result_need_fix', lang)
                severity = severity_label(top.severity, lang)
                detail = '\n'.join(issue.message for issue in issues)
                advice = '\n'.join(issue.suggestion for issue in issues if issue.suggestion)
                rules = ' '.join(dict.fromkeys(issue.rule_id for issue in issues))
                fill = CHECK_ROW_FILLS.get(top.severity)
            else:
                result = report_label('result_pass', lang)
                severity = detail = advice = rules = ''
                fill = None

            ws.append([entry.index, entry.start_raw, entry.end_raw, entry.text, result, severity, detail, advice, rules])
            if fill is not None:
                for column in range(1, len(headers) + 1):
                    ws.cell(row=ws.max_row, column=column).fill = fill

        for column, width in enumerate(CHECK_COLUMN_WIDTHS, start=1):
            ws.column_dimensions[get_column_letter(column)].width = width
        for row in ws.iter_rows(min_row=2, min_col=7, max_col=8):
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical='top')

        # 摘要表
        summary = wb.create_sheet(title=report_label('sheet_summary', lang))
        counts = report.counts()
        skipped = '；'.join(f"{item['rule_id']} {item['name']}" for item in report.skipped_rules)
        summary.append([report_label('summary_total', lang), len(report.entries)])
        summary.append([report_label('summary_error', lang), counts.get('error', 0)])
        summary.append([report_label('summary_warning', lang), counts.get('warning', 0)])
        summary.append([report_label('summary_info', lang), counts.get('info', 0)])
        summary.append([report_label('summary_skipped', lang), skipped or report_label('summary_none', lang)])
        summary.append([report_label('summary_dialogue_ignored', lang), report.dialogue_ignored])
        summary.column_dimensions['A'].width = 46
        summary.column_dimensions['B'].width = 40

        wb.save(output_path)
    except Exception as e:
        raise WriteError(f"写入检查报告 '{output_path}' 时出错: {e}") from e