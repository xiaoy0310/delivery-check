"""Excel导出：将对比结果生成Excel文件（3个sheet）"""

import json
import os
from datetime import datetime

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side


def export_to_excel(results: list[dict], output_path: str) -> str:
    """将对比结果导出为Excel文件，返回文件路径"""
    wb = openpyxl.Workbook()

    # Sheet 1: 明细对比
    ws1 = wb.active
    ws1.title = "明细对比"
    headers1 = ["品号", "AI识别品名", "接口品名", "AI数量", "接口数量", "差异", "匹配状态"]
    ws1.append(headers1)

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1F6392", end_color="1F6392", fill_type="solid")
    for cell in ws1[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")

    diff_fill = PatternFill(start_color="FFF4E6", end_color="FFF4E6", fill_type="solid")
    for row_data in results:
        row = [row_data.get(h, "") for h in headers1]
        ws1.append(row)
        if row_data.get("差异", 0) != 0 and row_data.get("匹配状态") == "一致":
            pass  # 一致的不标色
        if "不一致" in str(row_data.get("匹配状态", "")):
            for cell in ws1[ws1.max_row]:
                cell.fill = diff_fill

    for col in ws1.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws1.column_dimensions[col[0].column_letter].width = min(max_len + 4, 40)

    # Sheet 2: 汇总统计
    ws2 = wb.create_sheet("汇总统计")
    matched = len([r for r in results if r.get("匹配状态") == "一致"])
    mismatched = len([r for r in results if "不一致" in str(r.get("匹配状态", ""))])
    unmatched_ai = len([r for r in results if "请核对" in str(r.get("匹配状态", ""))])
    unmatched_api = len([r for r in results if "待核对" in str(r.get("匹配状态", ""))])
    total_diff = sum(r.get("差异", 0) for r in results)

    stats = [
        ["总项数", len(results)],
        ["一致项数", matched],
        ["数量不一致项数", mismatched],
        ["AI识别未匹配项数", unmatched_ai],
        ["接口未匹配项数", unmatched_api],
        ["总数量差异", total_diff],
    ]
    ws2.append(["统计项", "值"])
    for cell in ws2[1]:
        cell.font = header_font
        cell.fill = header_fill
    for row in stats:
        ws2.append(row)
    ws2.column_dimensions["A"].width = 20
    ws2.column_dimensions["B"].width = 15

    # Sheet 3: 单据总数对比
    ws3 = wb.create_sheet("单据总数对比")
    ws3.append(["单据号", "AI总数", "接口总数", "差异"])
    for cell in ws3[1]:
        cell.font = header_font
        cell.fill = header_fill

    # 按单据号汇总
    totals = {}
    for r in results:
        no = r.get("单据号", "未知")
        if no not in totals:
            totals[no] = {"AI总数": 0, "接口总数": 0}
        totals[no]["AI总数"] += r.get("AI数量", 0)
        totals[no]["接口总数"] += r.get("接口数量", 0)

    for no, vals in totals.items():
        diff = vals["接口总数"] - vals["AI总数"]
        ws3.append([no, vals["AI总数"], vals["接口总数"], diff])

    for col in ws3.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws3.column_dimensions[col[0].column_letter].width = min(max_len + 4, 30)

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    wb.save(output_path)
    return output_path
