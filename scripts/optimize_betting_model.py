#!/usr/bin/env python3
"""Optimize a capital-protection betting model with no-lookahead predictions.

Important: without historical bookmaker odds this script uses a synthetic
market proxy derived from Elo expected score and a configurable vig. Synthetic
results are useful for stress testing staking rules, not for claiming real
world profitability.
"""

from __future__ import annotations

import argparse
import csv
import math
import random
from collections import defaultdict, deque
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


def market_from_elo_expected(elo_expected: float, draw_rate: float) -> dict[str, float]:
    # Elo expected score is roughly P(home win) + 0.5 * P(draw).
    draw = min(max(draw_rate, 0.18), 0.32)
    home = min(max(elo_expected - 0.5 * draw, 0.02), 0.96 - draw)
    away = max(0.02, 1.0 - draw - home)
    total = home + draw + away
    return {"home": home / total, "draw": draw / total, "away": away / total}


def decimal_odds_from_fair_prob(prob: float, vig: float) -> float:
    # Equal proportional overround across the three-way market.
    return 1.0 / (prob * (1.0 + vig))


def generate_predictions(
    results: list[dict[str, str]],
    pre_elo: list[dict[str, str]],
    start: date,
    elo_beta: float,
    home_advantage_goals: float,
) -> list[dict[str, object]]:
    history_totals: deque[float] = deque(maxlen=2500)
    history_draws: deque[float] = deque(maxlen=2500)
    rows: list[dict[str, object]] = []

    for result, elo in zip(results, pre_elo):
        try:
            d = date.fromisoformat(result["date"])
            hs = int(float(result["home_score"]))
            away_score = int(float(result["away_score"]))
            home_elo = float(elo["home_elo_pre"])
            away_elo = float(elo["away_elo_pre"])
            elo_expected = float(elo["home_win_expected"])
        except (KeyError, TypeError, ValueError):
            continue

        if d >= start and len(history_totals) >= 200:
            neutral_team_goals = min(max((sum(history_totals) / len(history_totals)) / 2.0, 0.95), 1.65)
            draw_rate = sum(history_draws) / len(history_draws)
            elo_diff = (home_elo - away_elo) / 400.0
            listed_home_adv = 0.0 if parse_bool(result.get("neutral", "")) else home_advantage_goals
            home_lam = neutral_team_goals * math.exp(elo_beta * elo_diff) + listed_home_adv
            away_lam = neutral_team_goals * math.exp(-elo_beta * elo_diff)
            model = probs_from_poisson(home_lam, away_lam)
            market = market_from_elo_expected(elo_expected, draw_rate)
            rows.append({
                "date": result["date"],
                "tournament": result.get("tournament", ""),
                "home_team": result.get("home_team", ""),
                "away_team": result.get("away_team", ""),
                "actual": actual_outcome(hs, away_score),
                "model_home": model["home"],
                "model_draw": model["draw"],
                "model_away": model["away"],
                "market_home": market["home"],
                "market_draw": market["draw"],
                "market_away": market["away"],
            })

        history_totals.append(float(hs + away_score))
        history_draws.append(1.0 if hs == away_score else 0.0)

    return rows


def run_strategy(
    predictions: list[dict[str, object]],
    *,
    total_capital: float,
    edge_threshold: float,
    kelly_fraction: float,
    single_cap: float,
    daily_cap: float,
    stop_loss: float,
    vig: float,
) -> dict[str, object]:
    equity = total_capital
    peak = total_capital
    max_drawdown = 0.0
    total_staked = 0.0
    pnl = 0.0
    trades = 0
    wins = 0
    skipped_stop = 0
    trade_rows: list[dict[str, object]] = []
    daily_used: dict[str, float] = defaultdict(float)

    for row in predictions:
        if equity <= total_capital * (1.0 - stop_loss):
            skipped_stop += 1
            continue

        candidates = []
        for selection in ("home", "draw", "away"):
            model_p = float(row[f"model_{selection}"])
            market_p = float(row[f"market_{selection}"])
            edge = model_p - market_p
            odds = decimal_odds_from_fair_prob(market_p, vig)
            b = odds - 1.0
            full_kelly = (b * model_p - (1.0 - model_p)) / b if b > 0 else -1.0
            if edge >= edge_threshold and full_kelly > 0:
                candidates.append((edge, selection, model_p, market_p, odds, full_kelly))

        if not candidates:
            continue

        # One trade per match: take the strongest model-vs-market disagreement.
        edge, selection, model_p, market_p, odds, full_kelly = max(candidates, key=lambda x: x[0])
        date_key = str(row["date"])
        remaining_daily = max(0.0, total_capital * daily_cap - daily_used[date_key])
        stake = min(total_capital * single_cap, equity * full_kelly * kelly_fraction, remaining_daily)
        if stake <= 0:
            continue

        outcome_win = selection == row["actual"]
        trade_pnl = stake * (odds - 1.0) if outcome_win else -stake
        equity += trade_pnl
        pnl += trade_pnl
        total_staked += stake
        daily_used[date_key] += stake
        trades += 1
        wins += int(outcome_win)
        peak = max(peak, equity)
        max_drawdown = max(max_drawdown, (peak - equity) / peak if peak else 0.0)
        trade_rows.append({
            "date": row["date"],
            "tournament": row["tournament"],
            "home_team": row["home_team"],
            "away_team": row["away_team"],
            "selection": selection,
            "actual": row["actual"],
            "model_probability": round(model_p, 6),
            "synthetic_fair_probability": round(market_p, 6),
            "synthetic_decimal_odds": round(odds, 4),
            "edge": round(edge, 6),
            "stake": round(stake, 4),
            "pnl": round(trade_pnl, 4),
            "equity": round(equity, 4),
        })

    return {
        "edge_threshold": edge_threshold,
        "kelly_fraction": kelly_fraction,
        "single_cap": single_cap,
        "daily_cap": daily_cap,
        "stop_loss": stop_loss,
        "vig": vig,
        "trades": trades,
        "wins": wins,
        "win_rate": wins / trades if trades else 0.0,
        "total_staked": total_staked,
        "pnl": pnl,
        "ending_equity": equity,
        "roi_on_staked": pnl / total_staked if total_staked else 0.0,
        "max_drawdown": max_drawdown,
        "skipped_after_stop": skipped_stop,
        "trade_rows": trade_rows,
    }


def bootstrap_no_loss_probability(trade_pnls: list[float], total_capital: float, iterations: int, seed: int) -> float:
    if not trade_pnls:
        return 1.0
    rng = random.Random(seed)
    no_loss = 0
    n = len(trade_pnls)
    for _ in range(iterations):
        equity = total_capital
        for _ in range(n):
            equity += rng.choice(trade_pnls)
        if equity >= total_capital:
            no_loss += 1
    return no_loss / iterations


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True, type=Path)
    ap.add_argument("--pre-elo", required=True, type=Path)
    ap.add_argument("--summary-output", required=True, type=Path)
    ap.add_argument("--trades-output", required=True, type=Path)
    ap.add_argument("--capital", type=float, default=100.0)
    ap.add_argument("--validation-start", default="2010-01-01")
    ap.add_argument("--target-no-loss-probability", type=float, default=0.80)
    ap.add_argument("--min-trades", type=int, default=100)
    ap.add_argument("--bootstrap-iterations", type=int, default=300)
    ap.add_argument("--seed", type=int, default=20260625)
    ap.add_argument("--vig", type=float, default=0.06)
    args = ap.parse_args()

    results = read_csv(args.results)
    pre_elo = read_csv(args.pre_elo)
    predictions = generate_predictions(
        results,
        pre_elo,
        date.fromisoformat(args.validation_start),
        elo_beta=0.22,
        home_advantage_goals=0.10,
    )

    grid_rows: list[dict[str, object]] = []
    best = None
    for edge_threshold in (0.03, 0.04, 0.05, 0.06, 0.075, 0.10):
        for kelly_fraction in (0.02, 0.05, 0.10, 0.15, 0.25):
            for single_cap in (0.0005, 0.0010, 0.0015, 0.0025):
                result = run_strategy(
                    predictions,
                    total_capital=args.capital,
                    edge_threshold=edge_threshold,
                    kelly_fraction=kelly_fraction,
                    single_cap=single_cap,
                    daily_cap=0.0075,
                    stop_loss=0.03,
                    vig=args.vig,
                )
                trade_pnls = [float(r["pnl"]) for r in result["trade_rows"]]
                no_loss_prob = bootstrap_no_loss_probability(
                    trade_pnls,
                    args.capital,
                    args.bootstrap_iterations,
                    args.seed,
                )
                eligible = (
                    result["trades"] >= args.min_trades
                    and no_loss_prob >= args.target_no_loss_probability
                    and result["max_drawdown"] <= 0.03
                    and result["ending_equity"] >= args.capital
                )
                row = {
                    "data_mode": "SYNTHETIC_ODDS_ONLY",
                    "constraint_eligible": "YES" if eligible else "NO",
                    "paper_trade_status": "LOCKED_REAL_ODDS_REQUIRED",
                    "edge_threshold": edge_threshold,
                    "kelly_fraction": kelly_fraction,
                    "single_cap": single_cap,
                    "daily_cap": 0.0075,
                    "stop_loss": 0.03,
                    "vig": args.vig,
                    "trades": result["trades"],
                    "win_rate": round(result["win_rate"], 6),
                    "ending_equity": round(result["ending_equity"], 4),
                    "pnl": round(result["pnl"], 4),
                    "roi_on_staked": round(result["roi_on_staked"], 6),
                    "max_drawdown": round(result["max_drawdown"], 6),
                    "bootstrap_no_loss_probability": round(no_loss_prob, 6),
                    "reason": "Synthetic odds; require real historical/live odds before PAPER_TRADE_ELIGIBLE.",
                }
                grid_rows.append(row)
                if eligible:
                    score = (result["roi_on_staked"], result["ending_equity"], -result["max_drawdown"], result["trades"])
                    if best is None or score > best[0]:
                        best = (score, row, result)

    grid_rows.sort(key=lambda r: (r["constraint_eligible"] != "YES", -float(r["roi_on_staked"]), -float(r["ending_equity"])))
    write_csv(
        args.summary_output,
        grid_rows,
        [
            "data_mode",
            "constraint_eligible",
            "paper_trade_status",
            "edge_threshold",
            "kelly_fraction",
            "single_cap",
            "daily_cap",
            "stop_loss",
            "vig",
            "trades",
            "win_rate",
            "ending_equity",
            "pnl",
            "roi_on_staked",
            "max_drawdown",
            "bootstrap_no_loss_probability",
            "reason",
        ],
    )
    if best:
        write_csv(
            args.trades_output,
            best[2]["trade_rows"],
            [
                "date",
                "tournament",
                "home_team",
                "away_team",
                "selection",
                "actual",
                "model_probability",
                "synthetic_fair_probability",
                "synthetic_decimal_odds",
                "edge",
                "stake",
                "pnl",
                "equity",
            ],
        )
        print({"selected_model": best[1], "trades_output": str(args.trades_output)})
    else:
        write_csv(args.trades_output, [], ["date", "tournament", "home_team", "away_team", "selection", "actual", "model_probability", "synthetic_fair_probability", "synthetic_decimal_odds", "edge", "stake", "pnl", "equity"])
        print({"selected_model": None, "reason": "No configuration met the requested no-loss probability and drawdown constraints."})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
