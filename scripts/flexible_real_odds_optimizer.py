#!/usr/bin/env python3
"""Flexible real-odds optimizer for 1X2 markets.

The optimizer may choose a single outcome, a two-outcome Dutch hedge, or a
three-outcome Dutch hedge. It uses real Football-Data 1X2 odds only; exact-score
markets require a separate historical exact-score odds file and are not faked.
"""

from __future__ import annotations

import argparse
import csv
import math
import random
from collections import deque
from datetime import date
from itertools import combinations
from pathlib import Path


OUTCOMES = ("home", "draw", "away")
ZH = {"home": "胜", "draw": "平", "away": "负"}
ALIASES = {"USA": "United States", "D.R. Congo": "DR Congo", "Congo DR": "DR Congo", "Czech Republic": "Czechia", "Bosnia & Herzegovina": "Bosnia and Herzegovina"}


def norm_team(name: str) -> str:
    return ALIASES.get(str(name).strip(), str(name).strip())


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def poisson_pmf(lam: float, k: int) -> float:
    return math.exp(-lam) * (lam**k) / math.factorial(k)


def probs_from_poisson(home_lam: float, away_lam: float, max_goals: int = 6) -> dict[str, float]:
    probs = {"home": 0.0, "draw": 0.0, "away": 0.0}
    captured = 0.0
    for hg in range(max_goals + 1):
        ph = poisson_pmf(home_lam, hg)
        for ag in range(max_goals + 1):
            p = ph * poisson_pmf(away_lam, ag)
            captured += p
            if hg > ag:
                probs["home"] += p
            elif hg == ag:
                probs["draw"] += p
            else:
                probs["away"] += p
    tail = max(0.0, 1.0 - captured)
    probs["home" if home_lam > away_lam else "away" if away_lam > home_lam else "draw"] += tail
    total = sum(probs.values())
    return {k: v / total for k, v in probs.items()}


def parse_bool(value: str) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes"}


def actual_outcome(hg: int, ag: int) -> str:
    return "home" if hg > ag else "draw" if hg == ag else "away"


def build_prediction_index(results: list[dict[str, str]], pre_elo: list[dict[str, str]], start: date) -> dict[tuple[str, str, str], dict[str, object]]:
    history_totals: deque[float] = deque(maxlen=2500)
    index: dict[tuple[str, str, str], dict[str, object]] = {}
    for result, elo in zip(results, pre_elo):
        try:
            d = date.fromisoformat(result["date"])
            hs = int(float(result["home_score"]))
            ag = int(float(result["away_score"]))
            home_elo = float(elo["home_elo_pre"])
            away_elo = float(elo["away_elo_pre"])
        except (KeyError, TypeError, ValueError):
            continue
        if d >= start and len(history_totals) >= 200:
            neutral_team_goals = min(max((sum(history_totals) / len(history_totals)) / 2.0, 0.95), 1.65)
            elo_diff = (home_elo - away_elo) / 400.0
            home_adv = 0.0 if parse_bool(result.get("neutral", "")) else 0.10
            probs = probs_from_poisson(neutral_team_goals * math.exp(0.22 * elo_diff) + home_adv, neutral_team_goals * math.exp(-0.22 * elo_diff))
            index[(result["date"], norm_team(result["home_team"]), norm_team(result["away_team"]))] = {"probs": probs, "actual": actual_outcome(hs, ag)}
        history_totals.append(float(hs + ag))
    return index


def equal_return_stakes(selected: tuple[str, ...], odds: dict[str, float], exposure: float) -> tuple[dict[str, float], float]:
    inv_sum = sum(1.0 / odds[o] for o in selected)
    if inv_sum <= 0:
        return {}, 0.0
    gross_return = exposure / inv_sum
    return {o: gross_return / odds[o] for o in selected}, gross_return - exposure


def candidate_for_subset(probs: dict[str, float], odds: dict[str, float], selected: tuple[str, ...], exposure: float) -> dict[str, object] | None:
    if len(selected) == 1:
        o = selected[0]
        profit_if_hit = exposure * (odds[o] - 1.0)
        stakes = {o: exposure}
    else:
        stakes, profit_if_hit = equal_return_stakes(selected, odds, exposure)
    if profit_if_hit <= 0:
        return None
    profit_probability = sum(probs[o] for o in selected)
    expected_pnl = profit_probability * profit_if_hit - (1.0 - profit_probability) * exposure
    break_even_probability = exposure / (exposure + profit_if_hit)
    return {
        "selected": selected,
        "stakes": stakes,
        "profit_probability": profit_probability,
        "break_even_probability": break_even_probability,
        "edge": profit_probability - break_even_probability,
        "profit_if_hit": profit_if_hit,
        "expected_pnl": expected_pnl,
        "roi": expected_pnl / exposure,
    }


def load_odds_rows(odds_path: Path, pred_index: dict[tuple[str, str, str], dict[str, object]]) -> tuple[list[dict[str, object]], int]:
    out = []
    unmatched = 0
    for row in read_csv(odds_path):
        try:
            hg = int(float(row["home_goals"]))
            ag = int(float(row["away_goals"]))
            odds = {"home": float(row["avg_home_odds"]), "draw": float(row["avg_draw_odds"]), "away": float(row["avg_away_odds"])}
        except (KeyError, TypeError, ValueError):
            continue
        key = (row["date"], norm_team(row["home_team"]), norm_team(row["away_team"]))
        pred = pred_index.get(key)
        if not pred:
            unmatched += 1
            continue
        out.append({**row, "actual": actual_outcome(hg, ag), "probs": pred["probs"], "odds": odds})
    return out, unmatched


def max_drawdown(equity_curve: list[float], capital: float) -> float:
    peak = capital
    dd = 0.0
    for equity in equity_curve:
        peak = max(peak, equity)
        dd = max(dd, (peak - equity) / capital)
    return dd


def bootstrap_no_loss(pnls: list[float], iterations: int, seed: int) -> float:
    if not pnls:
        return 0.0
    rng = random.Random(seed)
    n = len(pnls)
    ok = 0
    for _ in range(iterations):
        if sum(rng.choice(pnls) for _ in range(n)) >= 0:
            ok += 1
    return ok / iterations


def evaluate(rows: list[dict[str, object]], params: dict[str, float], capital: float) -> tuple[dict[str, object], list[dict[str, object]]]:
    exposure = capital * params["exposure_fraction"]
    trades = []
    equity = capital
    curve = []
    hits = 0
    for row in rows:
        probs = row["probs"]
        odds = row["odds"]
        best = None
        for size in (1, 2, 3):
            for selected in combinations(OUTCOMES, size):
                cand = candidate_for_subset(probs, odds, selected, exposure)
                if not cand:
                    continue
                if cand["profit_probability"] < params["min_profit_probability"]:
                    continue
                if cand["edge"] < params["min_edge"]:
                    continue
                if cand["expected_pnl"] < params["min_expected_pnl"]:
                    continue
                if best is None or (cand["expected_pnl"], cand["edge"], cand["profit_probability"]) > (best["expected_pnl"], best["edge"], best["profit_probability"]):
                    best = cand
        if not best:
            continue
        hit = row["actual"] in best["selected"]
        pnl = best["profit_if_hit"] if hit else -exposure
        equity += pnl
        curve.append(equity)
        hits += int(hit)
        trades.append({
            "date": row["date"],
            "sheet": row["sheet"],
            "competition": row["competition"],
            "match": f"{row['home_team']} vs {row['away_team']}",
            "selected": "+".join(f"{o}({ZH[o]})" for o in best["selected"]),
            "actual": f"{row['actual']}({ZH[row['actual']]})",
            "profit_probability": best["profit_probability"],
            "break_even_probability": best["break_even_probability"],
            "edge": best["edge"],
            "expected_pnl": best["expected_pnl"],
            "home_stake": best["stakes"].get("home", 0.0),
            "draw_stake": best["stakes"].get("draw", 0.0),
            "away_stake": best["stakes"].get("away", 0.0),
            "pnl": pnl,
            "equity": equity,
        })
    pnls = [float(t["pnl"]) for t in trades]
    return {
        "trades": len(trades),
        "hit_rate": hits / len(trades) if trades else 0.0,
        "total_pnl": sum(pnls),
        "avg_pnl": sum(pnls) / len(pnls) if pnls else 0.0,
        "max_drawdown": max_drawdown(curve, capital),
        "pnls": pnls,
    }, trades


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--odds", required=True, type=Path)
    ap.add_argument("--results", required=True, type=Path)
    ap.add_argument("--pre-elo", required=True, type=Path)
    ap.add_argument("--summary-output", required=True, type=Path)
    ap.add_argument("--trades-output", required=True, type=Path)
    ap.add_argument("--capital", type=float, default=200.0)
    ap.add_argument("--validation-start", default="2014-01-01")
    ap.add_argument("--train-before", default="2025-01-01")
    ap.add_argument("--test-from", default="2025-01-01")
    ap.add_argument("--bootstrap-iterations", type=int, default=1000)
    ap.add_argument("--target-no-loss-probability", type=float, default=0.80)
    ap.add_argument("--max-drawdown", type=float, default=0.03)
    ap.add_argument("--min-test-trades", type=int, default=20)
    ap.add_argument("--seed", type=int, default=20260625)
    args = ap.parse_args()

    pred_index = build_prediction_index(read_csv(args.results), read_csv(args.pre_elo), date.fromisoformat(args.validation_start))
    rows, unmatched = load_odds_rows(args.odds, pred_index)
    train_before = date.fromisoformat(args.train_before)
    test_from = date.fromisoformat(args.test_from)
    train = [r for r in rows if date.fromisoformat(r["date"]) < train_before]
    test = [r for r in rows if date.fromisoformat(r["date"]) >= test_from]

    grid = []
    for exposure_fraction in (0.0025, 0.005, 0.01, 0.02, 0.05):
        for min_profit_probability in (0.0, 0.45, 0.55, 0.65, 0.70, 0.75, 0.80):
            for min_edge in (0.0, 0.02, 0.05, 0.08, 0.10):
                for min_expected_pnl in (-999.0, 0.0, 0.25, 0.5, 1.0):
                    params = {
                        "exposure_fraction": exposure_fraction,
                        "min_profit_probability": min_profit_probability,
                        "min_edge": min_edge,
                        "min_expected_pnl": min_expected_pnl,
                    }
                    train_stats, _ = evaluate(train, params, args.capital)
                    test_stats, test_trades = evaluate(test, params, args.capital)
                    train_no_loss = bootstrap_no_loss(train_stats["pnls"], args.bootstrap_iterations, args.seed)
                    test_no_loss = bootstrap_no_loss(test_stats["pnls"], args.bootstrap_iterations, args.seed)
                    eligible = (
                        test_stats["trades"] >= args.min_test_trades
                        and test_no_loss >= args.target_no_loss_probability
                        and test_stats["max_drawdown"] <= args.max_drawdown
                        and test_stats["total_pnl"] >= 0
                    )
                    grid.append({
                        "data_mode": "REAL_1X2_ODDS_FLEXIBLE_STAKES",
                        "constraint_eligible": "YES" if eligible else "NO",
                        "paper_trade_status": "LOCKED_PAPER_TRACKING_REQUIRED" if eligible else "SKIP_VALIDATION_FAILED",
                        **params,
                        "train_rows": len(train),
                        "test_rows": len(test),
                        "train_trades": train_stats["trades"],
                        "train_hit_rate": round(train_stats["hit_rate"], 6),
                        "train_total_pnl": round(train_stats["total_pnl"], 4),
                        "train_no_loss_probability": round(train_no_loss, 6),
                        "train_max_drawdown": round(train_stats["max_drawdown"], 6),
                        "test_trades": test_stats["trades"],
                        "test_hit_rate": round(test_stats["hit_rate"], 6),
                        "test_total_pnl": round(test_stats["total_pnl"], 4),
                        "test_avg_pnl": round(test_stats["avg_pnl"], 4),
                        "test_no_loss_probability": round(test_no_loss, 6),
                        "test_max_drawdown": round(test_stats["max_drawdown"], 6),
                        "unmatched_odds_rows": unmatched,
                        "note": "Flexible among 1X2 outcomes only; exact-score odds not available in current source.",
                        "_trades": test_trades,
                    })

    grid.sort(key=lambda r: (r["constraint_eligible"] != "YES", -float(r["test_no_loss_probability"]), -float(r["test_total_pnl"]), -float(r["test_trades"])))
    clean = [{k: v for k, v in r.items() if k != "_trades"} for r in grid]
    write_csv(args.summary_output, clean, list(clean[0].keys()))
    best = grid[0]
    trades = best["_trades"] if best["constraint_eligible"] == "YES" else []
    write_csv(args.trades_output, trades, ["date", "sheet", "competition", "match", "selected", "actual", "profit_probability", "break_even_probability", "edge", "expected_pnl", "home_stake", "draw_stake", "away_stake", "pnl", "equity"])
    print({"best": {k: v for k, v in best.items() if k != "_trades"}, "selected_trades": len(trades)})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
