#!/usr/bin/env python3
"""Import Football-Data World Cup XLSX odds into an auditable CSV."""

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
            avg_h = f(values[idx["H-Avg"]]) if "H-Avg" in idx else f(values[idx.get("H_Avg", -1)])
            avg_d = f(values[idx["D-Avg"]]) if "D-Avg" in idx else f(values[idx.get("D_Avg", -1)])
            avg_a = f(values[idx["A-Avg"]]) if "A-Avg" in idx else f(values[idx.get("A_Avg", -1)])
            if not (avg_h and avg_d and avg_a):
                continue
            competition = values[idx["Competition"]] if "Competition" in idx else sheet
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
                "max_home_odds": f(values[idx["H-Max"]]) if "H-Max" in idx else "",
                "max_draw_odds": f(values[idx["D-Max"]]) if "D-Max" in idx else "",
                "max_away_odds": f(values[idx["A-Max"]]) if "A-Max" in idx else "",
                "bet365_home_odds": f(values[idx["bet365-H"]]) if "bet365-H" in idx else "",
                "bet365_draw_odds": f(values[idx["bet365-D"]]) if "bet365-D" in idx else "",
                "bet365_away_odds": f(values[idx["bet365-A"]]) if "bet365-A" in idx else "",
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
        "bet365_home_odds", "bet365_draw_odds", "bet365_away_odds",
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
