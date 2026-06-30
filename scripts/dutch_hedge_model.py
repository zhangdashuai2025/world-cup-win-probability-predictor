#!/usr/bin/env python3
"""Two-of-three 1X2 Dutch hedge model.

The model covers two outcomes in a 1X2 market and deliberately leaves one
outcome uncovered. It can raise the probability of a profitable result, but the
uncovered outcome can lose the whole allocated match exposure.
"""

from __future__ import annotations

import argparse
import csv
import math
from collections import deque
from datetime import date
from pathlib import Path


OUTCOMES = ("home", "draw", "away")
ZH = {"home": "胜", "draw": "平", "away": "负"}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for row in rows:
            w.writerow(row)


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


def actual_outcome(home_score: int, away_score: int) -> str:
    if home_score > away_score:
        return "home"
    if home_score == away_score:
        return "draw"
    return "away"


def equal_profit_stakes(
    selected: tuple[str, str],
    odds: dict[str, float],
    total_exposure: float,
) -> tuple[dict[str, float], float, float]:
    inv_sum = sum(1.0 / odds[o] for o in selected)
    if inv_sum <= 0:
        return {}, 0.0, -total_exposure
    gross_return = total_exposure / inv_sum
    stakes = {o: gross_return / odds[o] for o in selected}
    selected_profit = gross_return - total_exposure
    uncovered_loss = -total_exposure
    return stakes, selected_profit, uncovered_loss


def best_pair(
    probs: dict[str, float],
    odds: dict[str, float],
    total_exposure: float,
    objective: str,
) -> dict[str, object]:
    candidates = []
    for omitted in OUTCOMES:
        selected = tuple(o for o in OUTCOMES if o != omitted)
        stakes, selected_profit, uncovered_loss = equal_profit_stakes(selected, odds, total_exposure)
        profit_probability = sum(probs[o] for o in selected)
        expected_pnl = profit_probability * selected_profit + probs[omitted] * uncovered_loss
        roi_on_exposure = expected_pnl / total_exposure if total_exposure else 0.0
        candidates.append({
            "selected": selected,
            "omitted": omitted,
            "stakes": stakes,
            "profit_probability": profit_probability,
            "selected_profit": selected_profit,
            "uncovered_loss": uncovered_loss,
            "expected_pnl": expected_pnl,
            "roi_on_exposure": roi_on_exposure,
        })
    if objective == "highest_win_rate":
        return max(candidates, key=lambda r: (r["profit_probability"], r["expected_pnl"]))
    return max(candidates, key=lambda r: (r["expected_pnl"], r["profit_probability"]))


def historical_predictions(results_path: Path, pre_elo_path: Path, start: date) -> list[dict[str, object]]:
    results = read_csv(results_path)
    pre_elo = read_csv(pre_elo_path)
    history_totals: deque[float] = deque(maxlen=2500)
    rows: list[dict[str, object]] = []
    for result, elo in zip(results, pre_elo):
        try:
            d = date.fromisoformat(result["date"])
            hs = int(float(result["home_score"]))
            away_score = int(float(result["away_score"]))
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
            rows.append({
                "date": result["date"],
                "tournament": result.get("tournament", ""),
                "home_team": result.get("home_team", ""),
                "away_team": result.get("away_team", ""),
                "actual": actual_outcome(hs, away_score),
                **{f"prob_{o}": probs[o] for o in OUTCOMES},
            })
        history_totals.append(float(hs + away_score))
    return rows


def summarize_history(
    rows: list[dict[str, object]],
    odds: dict[str, float],
    exposure: float,
    objective: str,
    min_profit_probability: float = 0.0,
) -> dict[str, object]:
    pnl = 0.0
    wins = 0
    bets = 0
    max_dd = 0.0
    equity = 0.0
    peak = 0.0
    profit_probs = []
    skipped = 0
    for row in rows:
        probs = {o: float(row[f"prob_{o}"]) for o in OUTCOMES}
        pick = best_pair(probs, odds, exposure, objective)
        if float(pick["profit_probability"]) < min_profit_probability:
            skipped += 1
            continue
        hit = row["actual"] in pick["selected"]
        trade_pnl = pick["selected_profit"] if hit else pick["uncovered_loss"]
        pnl += trade_pnl
        equity += trade_pnl
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
        wins += int(hit)
        bets += 1
        profit_probs.append(float(pick["profit_probability"]))
    return {
        "min_profit_probability": min_profit_probability,
        "history_bets": bets,
        "history_skipped": skipped,
        "historical_hit_rate": wins / bets if bets else 0.0,
        "average_model_profit_probability": sum(profit_probs) / len(profit_probs) if profit_probs else 0.0,
        "historical_pnl_per_200_exposure": pnl / bets if bets else 0.0,
        "historical_total_pnl_units": pnl,
        "historical_max_drawdown_units": max_dd,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--match-model", required=True, type=Path)
    ap.add_argument("--results", required=True, type=Path)
    ap.add_argument("--pre-elo", required=True, type=Path)
    ap.add_argument("--fixtures-output", required=True, type=Path)
    ap.add_argument("--summary-output", required=True, type=Path)
    ap.add_argument("--threshold-output", required=True, type=Path)
    ap.add_argument("--capital", type=float, default=200.0)
    ap.add_argument("--match-exposure-fraction", type=float, default=1.0)
    ap.add_argument("--home-odds", type=float, default=2.5)
    ap.add_argument("--draw-odds", type=float, default=2.5)
    ap.add_argument("--away-odds", type=float, default=2.5)
    ap.add_argument("--objective", choices=["highest_win_rate", "highest_ev"], default="highest_win_rate")
    ap.add_argument("--min-profit-probability", type=float, default=0.0)
    ap.add_argument("--validation-start", default="2010-01-01")
    args = ap.parse_args()

    odds = {"home": args.home_odds, "draw": args.draw_odds, "away": args.away_odds}
    exposure = args.capital * args.match_exposure_fraction
    pair_stakes, selected_profit_example, uncovered_loss_example = equal_profit_stakes(("home", "away"), odds, exposure)
    break_even_profit_probability = exposure / (exposure + selected_profit_example) if selected_profit_example > 0 else 1.0
    hist_rows = historical_predictions(args.results, args.pre_elo, date.fromisoformat(args.validation_start))
    threshold_rows: list[dict[str, object]] = []
    for threshold in [0.0, 0.65, 0.70, 0.72, 0.74, 0.76, 0.78, 0.80, 0.82, 0.84, 0.86, 0.88, 0.90]:
        all_s = summarize_history(hist_rows, odds, exposure, args.objective, threshold)
        wc_s = summarize_history([r for r in hist_rows if r["tournament"] == "FIFA World Cup"], odds, exposure, args.objective, threshold)
        for scope, summary in (("all_international", all_s), ("fifa_world_cup", wc_s)):
            threshold_rows.append({
                "scope_范围": scope,
                "threshold_入场最低盈利概率": threshold,
                "break_even_probability_盈亏平衡概率": round(break_even_profit_probability, 6),
                "history_bets_历史入场数": summary["history_bets"],
                "history_skipped_历史跳过数": summary["history_skipped"],
                "historical_hit_rate_历史命中率": round(summary["historical_hit_rate"], 6),
                "average_model_profit_probability_平均模型盈利概率": round(summary["average_model_profit_probability"], 6),
                "pnl_per_trade_单笔平均盈亏": round(summary["historical_pnl_per_200_exposure"], 6),
                "total_pnl_units_总盈亏单位": round(summary["historical_total_pnl_units"], 6),
                "status_状态": "ODDS_ASSUMPTION_ONLY",
            })

    eligible_thresholds = [
        r for r in threshold_rows
        if r["scope_范围"] == "all_international"
        and int(r["history_bets_历史入场数"]) >= 100
        and float(r["historical_hit_rate_历史命中率"]) >= break_even_profit_probability
    ]
    if args.min_profit_probability > 0:
        active_threshold = args.min_profit_probability
    elif eligible_thresholds:
        best_threshold = max(eligible_thresholds, key=lambda r: (float(r["pnl_per_trade_单笔平均盈亏"]), float(r["historical_hit_rate_历史命中率"])))
        active_threshold = float(best_threshold["threshold_入场最低盈利概率"])
    else:
        active_threshold = break_even_profit_probability

    model_rows = read_csv(args.match_model)
    fixture_rows: list[dict[str, object]] = []
    for row in model_rows:
        try:
            probs = {"home": float(row["home_win"]), "draw": float(row["draw"]), "away": float(row["away_win"])}
        except (KeyError, ValueError):
            continue
        pick = best_pair(probs, odds, exposure, args.objective)
        action_status = "SIMULATED_ENTRY" if float(pick["profit_probability"]) >= active_threshold else "SKIP_BELOW_THRESHOLD"
        selected = pick["selected"]
        stakes = pick["stakes"]
        fixture_rows.append({
            "match_id": row.get("match_id", ""),
            "match": f"{row.get('home_team','')} vs {row.get('away_team','')}",
            "model_home_win_胜": round(probs["home"], 6),
            "model_draw_平": round(probs["draw"], 6),
            "model_away_win_负": round(probs["away"], 6),
            "cover_outcomes_覆盖结果": "+".join(f"{o}({ZH[o]})" for o in selected),
            "omit_outcome_放弃结果": f"{pick['omitted']}({ZH[pick['omitted']]})",
            "profit_probability_盈利概率": round(pick["profit_probability"], 6),
            "home_stake_胜下注": round(stakes.get("home", 0.0), 4),
            "draw_stake_平下注": round(stakes.get("draw", 0.0), 4),
            "away_stake_负下注": round(stakes.get("away", 0.0), 4),
            "total_exposure_总投入": round(exposure, 4),
            "profit_if_covered_命中盈利": round(pick["selected_profit"], 4),
            "loss_if_omitted_未覆盖亏损": round(pick["uncovered_loss"], 4),
            "expected_pnl_期望收益": round(pick["expected_pnl"], 4),
            "roi_on_exposure_投入收益率": round(pick["roi_on_exposure"], 6),
            "active_threshold_入场阈值": round(active_threshold, 6),
            "break_even_probability_盈亏平衡概率": round(break_even_profit_probability, 6),
            "status_状态": action_status,
            "note_备注": "Uses supplied/assumed 1X2 odds; replace with real odds before any paper-trade decision.",
        })

    all_summary = summarize_history(hist_rows, odds, exposure, args.objective, active_threshold)
    wc_summary = summarize_history([r for r in hist_rows if r["tournament"] == "FIFA World Cup"], odds, exposure, args.objective, active_threshold)
    summary_rows = [
        {
            "scope_范围": "all_international_since_" + args.validation_start,
            "capital_本金": args.capital,
            "match_exposure_fraction_单场投入比例": args.match_exposure_fraction,
            "odds_赔率": f"home={args.home_odds},draw={args.draw_odds},away={args.away_odds}",
            "break_even_probability_盈亏平衡概率": round(break_even_profit_probability, 6),
            "active_threshold_入场阈值": round(active_threshold, 6),
            **{k: round(v, 6) if isinstance(v, float) else v for k, v in all_summary.items()},
            "status_状态": "ODDS_ASSUMPTION_ONLY",
        },
        {
            "scope_范围": "fifa_world_cup_since_" + args.validation_start,
            "capital_本金": args.capital,
            "match_exposure_fraction_单场投入比例": args.match_exposure_fraction,
            "odds_赔率": f"home={args.home_odds},draw={args.draw_odds},away={args.away_odds}",
            "break_even_probability_盈亏平衡概率": round(break_even_profit_probability, 6),
            "active_threshold_入场阈值": round(active_threshold, 6),
            **{k: round(v, 6) if isinstance(v, float) else v for k, v in wc_summary.items()},
            "status_状态": "ODDS_ASSUMPTION_ONLY",
        },
    ]

    write_csv(args.fixtures_output, fixture_rows, list(fixture_rows[0].keys()) if fixture_rows else [
        "match_id", "match", "status_状态"
    ])
    write_csv(args.summary_output, summary_rows, list(summary_rows[0].keys()))
    write_csv(args.threshold_output, threshold_rows, list(threshold_rows[0].keys()))
    print({"fixture_rows": len(fixture_rows), "summary": summary_rows})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
