#!/usr/bin/env python3
"""Find 1X2 cross-book arbitrage from real max odds.

Uses H-Max/D-Max/A-Max from Football-Data. This is a market-price arbitrage
screen, not a predictive edge. It assumes the user can actually access all max
prices at the same time and that limits/cancellations/slippage do not break the
trade.
"""

from __future__ import annotations

import argparse
import csv
from datetime import date
from pathlib import Path


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def outcome(hg: int, ag: int) -> str:
    if hg > ag:
        return "home"
    if hg == ag:
        return "draw"
    return "away"


def stake_plan(home_odds: float, draw_odds: float, away_odds: float, exposure: float) -> tuple[dict[str, float], float, float]:
    inv_sum = 1 / home_odds + 1 / draw_odds + 1 / away_odds
    gross_return = exposure / inv_sum
    return {
        "home": gross_return / home_odds,
        "draw": gross_return / draw_odds,
        "away": gross_return / away_odds,
    }, gross_return - exposure, inv_sum


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--odds", required=True, type=Path)
    ap.add_argument("--summary-output", required=True, type=Path)
    ap.add_argument("--trades-output", required=True, type=Path)
    ap.add_argument("--capital", type=float, default=200.0)
    ap.add_argument("--exposure-fraction", type=float, default=1.0)
    ap.add_argument("--train-before", default="2025-01-01")
    ap.add_argument("--test-from", default="2025-01-01")
    args = ap.parse_args()

    rows = read_csv(args.odds)
    exposure = args.capital * args.exposure_fraction
    train_before = date.fromisoformat(args.train_before)
    test_from = date.fromisoformat(args.test_from)
    trade_rows: list[dict[str, object]] = []

    for row in rows:
        try:
            d = date.fromisoformat(row["date"])
            h = float(row["max_home_odds"])
            dr = float(row["max_draw_odds"])
            a = float(row["max_away_odds"])
            hg = int(float(row["home_goals"]))
            ag = int(float(row["away_goals"]))
        except (KeyError, TypeError, ValueError):
            continue
        stakes, guaranteed_profit, inv_sum = stake_plan(h, dr, a, exposure)
        if inv_sum >= 1.0:
            continue
        actual = outcome(hg, ag)
        pnl = guaranteed_profit
        trade_rows.append({
            "period": "train" if d < train_before else "test" if d >= test_from else "gap",
            "date": row["date"],
            "competition": row.get("competition", ""),
            "match": f"{row.get('home_team','')} vs {row.get('away_team','')}",
            "home_odds_max": h,
            "draw_odds_max": dr,
            "away_odds_max": a,
            "inverse_sum": round(inv_sum, 8),
            "profit_margin": round(1 / inv_sum - 1, 8),
            "home_stake": round(stakes["home"], 4),
            "draw_stake": round(stakes["draw"], 4),
            "away_stake": round(stakes["away"], 4),
            "total_exposure": round(exposure, 4),
            "guaranteed_profit": round(guaranteed_profit, 4),
            "actual": actual,
            "pnl": round(pnl, 4),
            "status": "ARBITRAGE_IF_EXECUTABLE",
            "note": "Requires simultaneous access to max prices across books; execution risk not in historical data.",
        })

    summary_rows = []
    for period in ("train", "test", "all"):
        sample = trade_rows if period == "all" else [r for r in trade_rows if r["period"] == period]
        pnl = sum(float(r["pnl"]) for r in sample)
        summary_rows.append({
            "strategy": "1X2_MAX_ODDS_ARBITRAGE",
            "period": period,
            "capital": args.capital,
            "exposure_fraction": args.exposure_fraction,
            "opportunities": len(sample),
            "total_pnl": round(pnl, 4),
            "avg_profit_per_trade": round(pnl / len(sample), 4) if sample else 0,
            "historical_no_loss_probability": 1.0 if sample else "",
            "constraint_eligible_70": "YES" if sample else "NO_SAMPLE",
            "paper_trade_status": "LOCKED_EXECUTION_RISK_AND_LIVE_ODDS_REQUIRED",
            "note": "Theoretical arbitrage from historical max odds; live execution must be verified.",
        })

    write_csv(args.summary_output, summary_rows, list(summary_rows[0].keys()))
    write_csv(args.trades_output, trade_rows, list(trade_rows[0].keys()) if trade_rows else [
        "period", "date", "competition", "match", "status"
    ])
    print({"summary": summary_rows})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
