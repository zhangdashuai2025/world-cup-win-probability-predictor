from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT.parent / "data" / "worldcup_historical_odds_enriched.csv"
XLSX_PATH = ROOT / "reports" / "historical_odds_collection_2026-06-30.xlsx"


def read_rows() -> list[dict[str, str]]:
    with CSV_PATH.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def as_number(value: str):
    if value == "":
        return None
    try:
        return float(value)
    except ValueError:
        return value


def style_table(ws, widths: dict[int, int] | None = None) -> None:
    header_fill = PatternFill("solid", fgColor="1F4E78")
    header_font = Font(color="FFFFFF", bold=True)
    thin = Side(style="thin", color="D9E2F3")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = border
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    if widths:
        for col_idx, width in widths.items():
            ws.column_dimensions[get_column_letter(col_idx)].width = width


def build() -> None:
    rows = read_rows()
    wb = Workbook()

    summary = wb.active
    summary.title = "Summary"
    sheet_counts = Counter(r["sheet"] for r in rows)
    close_counts = Counter(r["closing_available"] for r in rows)
    summary_rows = [
        ("Rows collected / 已收集行数", len(rows)),
        ("Source / 来源", "football-data.co.uk WorldCup2026.xlsx"),
        ("WorldCup2026 rows / 2026 世界杯正赛行数", sheet_counts["WorldCup2026"]),
        ("WorldCup2026Qualifiers rows / 2026 预选赛行数", sheet_counts["WorldCup2026Qualifiers"]),
        ("WorldCup2022 rows / 2022 世界杯行数", sheet_counts["WorldCup2022"]),
        ("WorldCup2018 rows / 2018 世界杯行数", sheet_counts["WorldCup2018"]),
        ("WorldCup2014 rows / 2014 世界杯行数", sheet_counts["WorldCup2014"]),
        ("Explicit closing odds rows / 明确收盘赔率行数", close_counts["true"]),
        ("Closing proxy rows / 历史赔率代理行数", close_counts["false"]),
        ("Important note / 重要说明", "This file contains historical 1X2 odds. Explicit closing odds are only populated when source columns exist."),
        ("中文说明", "本表已收集历史胜平负赔率；只有源文件存在明确收盘字段时，才填写收盘赔率列。"),
    ]
    summary.append(["Metric / 指标", "Value / 数值"])
    for row in summary_rows:
        summary.append(row)
    style_table(summary, {1: 46, 2: 70})

    odds = wb.create_sheet("Odds Data")
    headers = list(rows[0].keys()) if rows else []
    odds.append(headers)
    numeric_cols = {
        "home_goals", "away_goals",
        "avg_home_odds", "avg_draw_odds", "avg_away_odds",
        "max_home_odds", "max_draw_odds", "max_away_odds",
        "close_avg_home_odds", "close_avg_draw_odds", "close_avg_away_odds",
        "close_max_home_odds", "close_max_draw_odds", "close_max_away_odds",
        "bet365_home_odds", "bet365_draw_odds", "bet365_away_odds",
        "pinnacle_home_odds", "pinnacle_draw_odds", "pinnacle_away_odds",
        "betfair_exchange_home_odds", "betfair_exchange_draw_odds", "betfair_exchange_away_odds",
        "source_row",
    }
    for r in rows:
        odds.append([as_number(r[h]) if h in numeric_cols else r[h] for h in headers])
    style_table(odds)
    for idx, header in enumerate(headers, start=1):
        if header in {"home_team", "away_team", "competition", "source_url"}:
            odds.column_dimensions[get_column_letter(idx)].width = 24
        elif "odds" in header:
            odds.column_dimensions[get_column_letter(idx)].width = 14
        else:
            odds.column_dimensions[get_column_letter(idx)].width = 16

    dictionary = wb.create_sheet("Data Dictionary")
    dictionary.append(["Field / 字段", "English", "中文"])
    dict_rows = [
        ("avg_*_odds", "Average 1X2 market odds in the source file.", "源文件中的胜平负平均赔率。"),
        ("max_*_odds", "Maximum 1X2 market odds in the source file.", "源文件中的胜平负最高赔率。"),
        ("close_avg_*_odds", "Explicit average closing odds, only if source columns exist.", "明确平均收盘赔率，仅当源文件存在对应字段时填写。"),
        ("close_max_*_odds", "Explicit maximum closing odds, only if source columns exist.", "明确最高收盘赔率，仅当源文件存在对应字段时填写。"),
        ("closing_available", "true if explicit closing columns are present for the row.", "如果该行存在明确收盘赔率字段，则为 true。"),
        ("bet365_*_odds", "Bet365 1X2 odds where available.", "可用时的 Bet365 胜平负赔率。"),
        ("pinnacle_*_odds", "Pinnacle/Pinny 1X2 odds where available.", "可用时的 Pinnacle/Pinny 胜平负赔率。"),
        ("betfair_exchange_*_odds", "Betfair exchange 1X2 odds where available.", "可用时的 Betfair Exchange 胜平负赔率。"),
    ]
    for row in dict_rows:
        dictionary.append(row)
    style_table(dictionary, {1: 26, 2: 62, 3: 62})

    audit = wb.create_sheet("Source Audit")
    audit.append(["Item / 项目", "Value / 数值"])
    audit_rows = [
        ("Primary source URL", "https://www.football-data.co.uk/WorldCup2026.xlsx"),
        ("Source website", "https://www.football-data.co.uk/data.php"),
        ("Collected CSV", str(CSV_PATH)),
        ("Generated workbook", str(XLSX_PATH)),
        ("Caveat", "Football-Data World Cup workbook currently has no explicit closing columns in this local snapshot."),
        ("限制说明", "当前本地快照没有明确收盘赔率字段；平均/最高赔率只能作为历史市场赔率代理。"),
    ]
    for row in audit_rows:
        audit.append(row)
    style_table(audit, {1: 28, 2: 95})

    wb.save(XLSX_PATH)
    print(XLSX_PATH)


if __name__ == "__main__":
    build()
