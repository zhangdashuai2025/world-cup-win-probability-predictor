#!/usr/bin/env python3
"""Two-of-three 1X2 Dutch hedge backtest using real Football-Data odds."""

from __future__ import annotations

import argparse
import csv
import math
import random
from collections import deque
from datetime import date
from pathlib import Path


OUTCOMES = ("home", "draw", "away")
ZH = {"home": "胜", "draw": "平", "away": "负"}


ALIASES = {
    "USA": "United States",
    "D.R. Congo": "DR Congo",
    "Congo DR": "DR Congo",
    "Czech Republic": "Czechia",
    "Bosnia & Herzegovina": "Bosnia and Herzegovina",
}


def norm_team(name: str) -> str:
    name = str(name).strip()
    return ALIASES.get(name, name)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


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
    if home_lam > away_lam:
        probs["home"] += tail
    elif away_lam > home_lam:
        probs["away"] += tail
    else:
        probs["draw"] += tail
    total = sum(probs.values())
    return {k: v / total for k, v in probs.items()}


def parse_bool(value: str) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes"}


def actual_outcome(hg: int, ag: int) -> str:
    if hg > ag:
        return "home"
    if hg == ag:
        return "draw"
    return "away"


def equal_profit_stakes(selected: tuple[str, str], odds: dict[str, float], exposure: float) -> tuple[dict[str, float], float, float]:
    inv_sum = sum(1.0 / odds[o] for o in selected)
    if inv_sum <= 0:
        return {}, 0.0, -exposure
    gross_return = exposure / inv_sum
    stakes = {o: gross_return / odds[o] for o in selected}
    return stakes, gross_return - exposure, -exposure


def best_pair(probs: dict[str, float], odds: dict[str, float], exposure: float, objective: str) -> dict[str, object] | None:
    candidates = []
    for omitted in OUTCOMES:
        selected = tuple(o for o in OUTCOMES if o != omitted)
        stakes, profit_if_hit, loss_if_miss = equal_profit_stakes(selected, odds, exposure)
        if profit_if_hit <= 0:
            continue
        profit_probability = sum(probs[o] for o in selected)
        expected_pnl = profit_probability * profit_if_hit + probs[omitted] * loss_if_miss
        candidates.append({
            "selected": selected,
            "omitted": omitted,
            "stakes": stakes,
            "profit_probability": profit_probability,
            "profit_if_hit": profit_if_hit,
            "loss_if_miss": loss_if_miss,
            "expected_pnl": expected_pnl,
            "roi": expected_pnl / exposure if exposure else 0.0,
        })
    if not candidates:
        return None
    if objective == "highest_win_rate":
        return max(candidates, key=lambda r: (r["profit_probability"], r["expected_pnl"]))
    return max(candidates, key=lambda r: (r["expected_pnl"], r["profit_probability"]))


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
            probs = probs_from_poisson(
                neutral_team_goals * math.exp(0.22 * elo_diff) + home_adv,
                neutral_team_goals * math.exp(-0.22 * elo_diff),
            )
            key = (result["date"], norm_team(result["home_team"]), norm_team(result["away_team"]))
            index[key] = {"probs": probs, "actual": actual_outcome(hs, ag)}
        history_totals.append(float(hs + ag))
    return index


def bootstrap_no_loss(pnls: list[float], iterations: int, seed: int) -> float:
    if not pnls:
        return 0.0
    rng = random.Random(seed)
    n = len(pnls)
    wins = 0
    for _ in range(iterations):
        total = sum(rng.choice(pnls) for _ in range(n))
        if total >= 0:
            wins += 1
    return wins / iterations


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--odds", required=True, type=Path)
    ap.add_argument("--results", required=True, type=Path)
    ap.add_argument("--pre-elo", required=True, type=Path)
    ap.add_argument("--summary-output", required=True, type=Path)
    ap.add_argument("--trades-output", required=True, type=Path)
    ap.add_argument("--capital", type=float, default=200.0)
    ap.add_argument("--validation-start", default="2014-01-01")
    ap.add_argument("--objective", choices=["highest_win_rate", "highest_ev"], default="highest_ev")
    ap.add_argument("--min-trades", type=int, default=20)
    ap.add_argument("--bootstrap-iterations", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20260625)
    ap.add_argument("--train-sheets", default="WorldCup2014,WorldCup2018")
    ap.add_argument("--test-sheets", default="WorldCup2022,WorldCup2026")
    args = ap.parse_args()

    pred_index = build_prediction_index(read_csv(args.results), read_csv(args.pre_elo), date.fromisoformat(args.validation_start))
    odds_rows = read_csv(args.odds)
    candidates = []
    unmatched = 0
    for row in odds_rows:
        try:
            hg = int(float(row["home_goals"]))
            ag = int(float(row["away_goals"]))
            odds = {
                "home": float(row["avg_home_odds"]),
                "draw": float(row["avg_draw_odds"]),
                "away": float(row["avg_away_odds"]),
            }
        except (KeyError, TypeError, ValueError):
            continue
        key = (row["date"], norm_team(row["home_team"]), norm_team(row["away_team"]))
        pred = pred_index.get(key)
        if not pred:
            unmatched += 1
            continue
        probs = pred["probs"]
        actual = actual_outcome(hg, ag)
        base_pick = best_pair(probs, odds, args.capital, args.objective)
        if not base_pick:
            continue
        candidates.append({
            **row,
            "actual": actual,
            **{f"prob_{o}": probs[o] for o in OUTCOMES},
            "base_profit_probability": base_pick["profit_probability"],
            "base_expected_pnl": base_pick["expected_pnl"],
        })

    thresholds = [0.0, 0.55, 0.60, 0.65, 0.70, 0.72, 0.74, 0.76, 0.78, 0.80, 0.82, 0.84]
    roi_thresholds = [-999, 0.0, 1.0, 2.5, 5.0, 10.0]
    train_sheets = {s.strip() for s in args.train_sheets.split(",") if s.strip()}
    test_sheets = {s.strip() for s in args.test_sheets.split(",") if s.strip()}

    def eval_params(sample: list[dict[str, object]], min_prob: float, min_ev: float) -> tuple[dict[str, object], list[dict[str, object]]]:
        trades = []
        pnl = 0.0
        hits = 0
        for row in sample:
            probs = {o: float(row[f"prob_{o}"]) for o in OUTCOMES}
            odds = {"home": float(row["avg_home_odds"]), "draw": float(row["avg_draw_odds"]), "away": float(row["avg_away_odds"])}
            pick = best_pair(probs, odds, args.capital, args.objective)
            if not pick:
                continue
            if float(pick["profit_probability"]) < min_prob or float(pick["expected_pnl"]) < min_ev:
                continue
            hit = row["actual"] in pick["selected"]
            trade_pnl = float(pick["profit_if_hit"] if hit else pick["loss_if_miss"])
            pnl += trade_pnl
            hits += int(hit)
            trades.append({**row, "pick": pick, "hit": hit, "pnl": trade_pnl})
        pnls = [float(t["pnl"]) for t in trades]
        no_loss = bootstrap_no_loss(pnls, args.bootstrap_iterations, args.seed)
        return {
            "trades": len(trades),
            "hit_rate": hits / len(trades) if trades else 0.0,
            "total_pnl": pnl,
            "avg_pnl_per_200": pnl / len(trades) if trades else 0.0,
            "bootstrap_no_loss_probability": no_loss,
        }, trades

    train_candidates = [r for r in candidates if r.get("sheet") in train_sheets]
    test_candidates = [r for r in candidates if r.get("sheet") in test_sheets]
    summary_rows = []
    best = None
    for min_prob in thresholds:
        for min_ev in roi_thresholds:
            train_stats, train_trades = eval_params(train_candidates, min_prob, min_ev)
            test_stats, test_trades = eval_params(test_candidates, min_prob, min_ev)
            eligible = train_stats["trades"] >= args.min_trades and train_stats["bootstrap_no_loss_probability"] >= 0.80 and train_stats["total_pnl"] >= 0
            summary = {
                "data_mode": "REAL_FOOTBALL_DATA_ODDS",
                "constraint_eligible": "YES" if eligible else "NO",
                "paper_trade_status": "LOCKED_PAPER_TRACKING_REQUIRED",
                "min_profit_probability": min_prob,
                "min_expected_pnl": min_ev,
                "train_sheets": ",".join(sorted(train_sheets)),
                "test_sheets": ",".join(sorted(test_sheets)),
                "train_trades": train_stats["trades"],
                "train_hit_rate": round(train_stats["hit_rate"], 6),
                "train_total_pnl": round(train_stats["total_pnl"], 4),
                "train_avg_pnl_per_200": round(train_stats["avg_pnl_per_200"], 4),
                "train_no_loss_probability": round(train_stats["bootstrap_no_loss_probability"], 6),
                "test_trades": test_stats["trades"],
                "test_hit_rate": round(test_stats["hit_rate"], 6),
                "test_total_pnl": round(test_stats["total_pnl"], 4),
                "test_avg_pnl_per_200": round(test_stats["avg_pnl_per_200"], 4),
                "test_no_loss_probability": round(test_stats["bootstrap_no_loss_probability"], 6),
                "unmatched_odds_rows": unmatched,
                "note": "Real historical average 1X2 odds from Football-Data; still simulation-only.",
            }
            summary_rows.append(summary)
            if eligible:
                score = (
                    train_stats["bootstrap_no_loss_probability"],
                    train_stats["avg_pnl_per_200"],
                    train_stats["hit_rate"],
                    train_stats["trades"],
                )
                if best is None or score > best[0]:
                    best = (score, summary, test_trades)

    summary_rows.sort(key=lambda r: (r["constraint_eligible"] != "YES", -float(r["train_no_loss_probability"]), -float(r["train_avg_pnl_per_200"]), -float(r["train_hit_rate"])))
    write_csv(args.summary_output, summary_rows, list(summary_rows[0].keys()))

    trade_rows = []
    if best:
        equity = args.capital
        for t in best[2]:
            pick = t["pick"]
            stakes = pick["stakes"]
            equity += float(t["pnl"])
            trade_rows.append({
                "date": t["date"],
                "competition": t["competition"],
                "match": f"{t['home_team']} vs {t['away_team']}",
                "selected_覆盖": "+".join(f"{o}({ZH[o]})" for o in pick["selected"]),
                "omitted_放弃": f"{pick['omitted']}({ZH[pick['omitted']]})",
                "actual": f"{t['actual']}({ZH[t['actual']]})",
                "profit_probability": round(float(pick["profit_probability"]), 6),
                "expected_pnl": round(float(pick["expected_pnl"]), 4),
                "home_odds": t["avg_home_odds"],
                "draw_odds": t["avg_draw_odds"],
                "away_odds": t["avg_away_odds"],
                "home_stake": round(stakes.get("home", 0.0), 4),
                "draw_stake": round(stakes.get("draw", 0.0), 4),
                "away_stake": round(stakes.get("away", 0.0), 4),
                "pnl": round(float(t["pnl"]), 4),
                "equity": round(equity, 4),
            })
    write_csv(args.trades_output, trade_rows, [
        "date", "competition", "match", "selected_覆盖", "omitted_放弃", "actual",
        "profit_probability", "expected_pnl", "home_odds", "draw_odds", "away_odds",
        "home_stake", "draw_stake", "away_stake", "pnl", "equity",
    ])
    print({"odds_rows_matched": len(candidates), "unmatched": unmatched, "selected": best[1] if best else None})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
