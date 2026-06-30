from __future__ import annotations

import csv
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill, Side, Border
from openpyxl.utils import get_column_letter


ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "reports" / "prediction_settlement_2026-06-30.csv"
XLSX_PATH = ROOT / "reports" / "prediction_settlement_2026-06-30.xlsx"


def read_rows() -> list[dict[str, str]]:
    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def parse_money(value: str) -> float | None:
    value = (value or "").strip()
    if not value:
        return None
    return float(value.replace("+", ""))


def build() -> None:
    rows = read_rows()
    wb = Workbook()
    ws = wb.active
    ws.title = "Prediction Log"

    headers = [
        "Prediction Date / 预测日期",
        "Match / 比赛",
        "Strategy / 策略",
        "Total Stake / 总投入",
        "Stake Plan / 押注比例",
        "Model Success Probability / 模型成功率",
        "Expected Value / 期望值",
        "Settlement Result / 实际赛果",
        "Gross Return / 回款",
        "Net Profit / 净收益",
        "Status / 成功失败",
        "Source Note / 来源说明",
    ]
    ws.append(headers)

    for row in rows:
        ws.append([
            row["prediction_date"],
            row["match"],
            row["strategy"],
            float(row["total_stake"]) if row["total_stake"] else None,
            row["stake_plan"],
            row["model_success_probability"],
            row["expected_value"],
            row["settlement_result_90min"],
            parse_money(row["gross_return"]),
            parse_money(row["net_profit"]),
            row["status"],
            row["source_note"],
        ])

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    header_fill = PatternFill("solid", fgColor="1F4E78")
    header_font = Font(color="FFFFFF", bold=True)
    thin = Side(style="thin", color="D9E2F3")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border

    status_fills = {
        "SUCCESS": PatternFill("solid", fgColor="C6EFCE"),
        "FAIL": PatternFill("solid", fgColor="FFC7CE"),
        "PENDING": PatternFill("solid", fgColor="FFEB9C"),
    }

    for row_idx in range(2, ws.max_row + 1):
        status = ws.cell(row=row_idx, column=11).value
        for col_idx in range(1, ws.max_column + 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.border = border
            cell.alignment = Alignment(vertical="top", wrap_text=True)
        if status in status_fills:
            ws.cell(row=row_idx, column=11).fill = status_fills[status]
            ws.cell(row=row_idx, column=11).font = Font(bold=True)

    number_formats = {
        4: "0.00",
        9: "0.00",
        10: "+0.00;-0.00;0.00",
    }
    for col_idx, fmt in number_formats.items():
        for row_idx in range(2, ws.max_row + 1):
            ws.cell(row=row_idx, column=col_idx).number_format = fmt

    widths = {
        1: 14, 2: 22, 3: 34, 4: 12, 5: 52, 6: 18,
        7: 16, 8: 24, 9: 12, 10: 12, 11: 14, 12: 36,
    }
    for col_idx, width in widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = width
    ws.row_dimensions[1].height = 34

    summary = wb.create_sheet("Summary")
    summary.append(["Metric / 指标", "Value / 数值"])
    verified = [r for r in rows if r["status"] in {"SUCCESS", "FAIL"}]
    success = [r for r in verified if r["status"] == "SUCCESS"]
    fail = [r for r in verified if r["status"] == "FAIL"]
    pending = [r for r in rows if r["status"] == "PENDING"]
    total_stake = sum(float(r["total_stake"]) for r in verified)
    total_return = sum(parse_money(r["gross_return"]) or 0 for r in verified)
    total_profit = sum(parse_money(r["net_profit"]) or 0 for r in verified)
    summary_rows = [
        ("Verified predictions / 已核验预测", len(verified)),
        ("Successful predictions / 成功预测", len(success)),
        ("Failed predictions / 失败预测", len(fail)),
        ("Pending predictions / 待核验预测", len(pending)),
        ("Total verified stake / 已核验总投入", total_stake),
        ("Total verified return / 已核验总回款", total_return),
        ("Total verified net profit / 已核验净收益", total_profit),
        ("Verified success rate / 已核验成功率", len(success) / len(verified) if verified else 0),
    ]
    for metric, value in summary_rows:
        summary.append([metric, value])

    for cell in summary[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")
        cell.border = border
    for row_idx in range(2, summary.max_row + 1):
        for col_idx in range(1, 3):
            summary.cell(row=row_idx, column=col_idx).border = border
    summary["B9"].number_format = "0.00%"
    summary.column_dimensions["A"].width = 42
    summary.column_dimensions["B"].width = 18

    notes = wb.create_sheet("Notes")
    notes.append(["English", "中文"])
    notes.append([
        "SUCCESS means the simulated strategy produced positive net profit after settlement.",
        "SUCCESS 表示该模拟策略在赛后结算为正收益。",
    ])
    notes.append([
        "FAIL means the simulated strategy produced negative net profit after settlement.",
        "FAIL 表示该模拟策略在赛后结算为负收益。",
    ])
    notes.append([
        "PENDING means the final result was not reliably verified when this workbook was generated.",
        "PENDING 表示生成表格时尚未可靠核验最终赛果。",
    ])
    notes.append([
        "This workbook is for research and paper trading only. It is not betting advice.",
        "本表仅用于研究和纸面模拟，不构成投注建议。",
    ])
    for cell in notes[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")
    notes.column_dimensions["A"].width = 70
    notes.column_dimensions["B"].width = 70
    for row in notes.iter_rows():
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = border

    wb.save(XLSX_PATH)
    print(XLSX_PATH)


if __name__ == "__main__":
    build()
