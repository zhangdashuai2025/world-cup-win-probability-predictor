#!/usr/bin/env python3
"""Import Football-Data World Cup XLSX odds into an auditable CSV.

The Football-Data World Cup workbook exposes historical 1X2 odds columns such
as H-Avg/D-Avg/A-Avg, H-Max/D-Max/A-Max, and selected bookmaker prices. Some
Football-Data league files also expose explicit closing columns (for example
AvgCH/AvgCD/AvgCA or MaxCH/MaxCD/MaxCA). This importer captures those fields
when present and otherwise marks closing odds as unavailable instead of
silently treating average odds as exact closing odds.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime
from pathlib import Path

import openpyxl


def as_date(value) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    return str(value)[:10]


def f(value):
    try:
        if value is None or value == "":
            return ""
        return float(value)
    except (TypeError, ValueError):
        return ""


def pick(values, idx: dict[str, int], names: list[str]):
    for name in names:
        if name in idx:
            return f(values[idx[name]])
    return ""


def get(values, idx: dict[str, int], name: str):
    if name in idx:
        return values[idx[name]]
    return ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--source-url", default="https://www.football-data.co.uk/data.php")
    args = ap.parse_args()

    wb = openpyxl.load_workbook(args.input, read_only=True, data_only=True)
    rows: list[dict[str, object]] = []
    wanted = [s for s in wb.sheetnames if s.startswith("WorldCup")]
    for sheet in wanted:
        ws = wb[sheet]
        header = [c for c in next(ws.iter_rows(min_row=1, max_row=1, values_only=True))]
        idx = {name: i for i, name in enumerate(header) if name}
        for row_num, values in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            try:
                home = values[idx["Home"]]
                away = values[idx["Away"]]
                date = values[idx["Date"]]
            except KeyError:
                continue
            if not home or not away or not date:
                continue
            hg = values[idx.get("HGFT", idx.get("HG", -1))] if idx.get("HGFT", idx.get("HG", -1)) >= 0 else ""
            ag = values[idx.get("AGFT", idx.get("AG", -1))] if idx.get("AGFT", idx.get("AG", -1)) >= 0 else ""
            avg_h = pick(values, idx, ["H-Avg", "H_Avg", "AvgH", "B365H"])
            avg_d = pick(values, idx, ["D-Avg", "D_Avg", "AvgD", "B365D"])
            avg_a = pick(values, idx, ["A-Avg", "A_Avg", "AvgA", "B365A"])
            if not (avg_h and avg_d and avg_a):
                continue
            competition = values[idx["Competition"]] if "Competition" in idx else sheet
            close_avg_h = pick(values, idx, ["AvgCH", "H-Close-Avg", "H_Close_Avg", "H-Closing-Avg"])
            close_avg_d = pick(values, idx, ["AvgCD", "D-Close-Avg", "D_Close_Avg", "D-Closing-Avg"])
            close_avg_a = pick(values, idx, ["AvgCA", "A-Close-Avg", "A_Close_Avg", "A-Closing-Avg"])
            close_max_h = pick(values, idx, ["MaxCH", "H-Close-Max", "H_Close_Max", "H-Closing-Max"])
            close_max_d = pick(values, idx, ["MaxCD", "D-Close-Max", "D_Close_Max", "D-Closing-Max"])
            close_max_a = pick(values, idx, ["MaxCA", "A-Close-Max", "A_Close_Max", "A-Closing-Max"])
            closing_available = bool(close_avg_h and close_avg_d and close_avg_a)
            rows.append({
                "competition": competition,
                "sheet": sheet,
                "date": as_date(date),
                "home_team": home,
                "away_team": away,
                "home_goals": hg if hg is not None else "",
                "away_goals": ag if ag is not None else "",
                "avg_home_odds": avg_h,
                "avg_draw_odds": avg_d,
                "avg_away_odds": avg_a,
                "max_home_odds": pick(values, idx, ["H-Max", "H_Max", "MaxH"]),
                "max_draw_odds": pick(values, idx, ["D-Max", "D_Max", "MaxD"]),
                "max_away_odds": pick(values, idx, ["A-Max", "A_Max", "MaxA"]),
                "closing_available": "true" if closing_available else "false",
                "close_avg_home_odds": close_avg_h,
                "close_avg_draw_odds": close_avg_d,
                "close_avg_away_odds": close_avg_a,
                "close_max_home_odds": close_max_h,
                "close_max_draw_odds": close_max_d,
                "close_max_away_odds": close_max_a,
                "bet365_home_odds": pick(values, idx, ["bet365-H", "B365H"]),
                "bet365_draw_odds": pick(values, idx, ["bet365-D", "B365D"]),
                "bet365_away_odds": pick(values, idx, ["bet365-A", "B365A"]),
                "pinnacle_home_odds": pick(values, idx, ["Pinny-H", "PSH", "PH"]),
                "pinnacle_draw_odds": pick(values, idx, ["Pinny-D", "PSD", "PD"]),
                "pinnacle_away_odds": pick(values, idx, ["Pinny-A", "PSA", "PA"]),
                "betfair_exchange_home_odds": pick(values, idx, ["Betfair_Exch-H"]),
                "betfair_exchange_draw_odds": pick(values, idx, ["Betfair_Exch-D"]),
                "betfair_exchange_away_odds": pick(values, idx, ["Betfair_Exch-A"]),
                "source": "football-data.co.uk",
                "source_url": args.source_url,
                "source_file": str(args.input.name),
                "source_sheet": sheet,
                "source_row": row_num,
            })

    args.output.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "competition", "sheet", "date", "home_team", "away_team", "home_goals", "away_goals",
        "avg_home_odds", "avg_draw_odds", "avg_away_odds",
        "max_home_odds", "max_draw_odds", "max_away_odds",
        "closing_available",
        "close_avg_home_odds", "close_avg_draw_odds", "close_avg_away_odds",
        "close_max_home_odds", "close_max_draw_odds", "close_max_away_odds",
        "bet365_home_odds", "bet365_draw_odds", "bet365_away_odds",
        "pinnacle_home_odds", "pinnacle_draw_odds", "pinnacle_away_odds",
        "betfair_exchange_home_odds", "betfair_exchange_draw_odds", "betfair_exchange_away_odds",
        "source", "source_url", "source_file", "source_sheet", "source_row",
    ]
    with args.output.open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print({"rows": len(rows), "sheets": wanted, "output": str(args.output)})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
