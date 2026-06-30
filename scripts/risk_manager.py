#!/usr/bin/env python3
"""Simulation-only World Cup market evaluator and simple historical backtester."""
import argparse
import csv
import json
import math
from pathlib import Path

SINGLE_CAP = 0.0025
DAILY_CAP = 0.0075
TOURNAMENT_STOP = 0.03


def fail(message, **extra):
    data = {"decision": "SKIP", "reason": message, **extra}
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return data


def market_probabilities(market):
    if len(market) < 2:
        raise ValueError("market must include all mutually exclusive outcomes")
    raw = {item["name"]: 1 / float(item["odds"]) for item in market}
    if any(float(item["odds"]) <= 1 for item in market):
        raise ValueError("all odds must be greater than 1")
    overround = sum(raw.values())
    return {key: value / overround for key, value in raw.items()}, overround


def evaluate(data):
    total = float(data["total_capital"])
    pool = float(data.get("risk_pool", total * 0.10))
    daily_used = float(data.get("daily_risk_used", 0))
    tournament_loss = float(data.get("tournament_loss", 0))
    p = float(data["model_probability"])
    candidate = data["candidate"]
    min_edge = float(data.get("min_edge", 0.05))
    quality = data.get("data_quality", "low").lower()
    if total <= 0 or pool <= 0 or not 0 < p < 1:
        return fail("invalid capital or model probability")
    if quality != "high":
        return fail("data quality is not high", data_quality=quality)
    if tournament_loss >= total * TOURNAMENT_STOP:
        return fail("tournament drawdown stop is active")
    if daily_used >= total * DAILY_CAP:
        return fail("daily risk cap is exhausted")
    try:
        probabilities, overround = market_probabilities(data["market"])
    except (KeyError, TypeError, ValueError) as exc:
        return fail(str(exc))
    if candidate not in probabilities:
        return fail("candidate is not in the submitted market")
    odds = next(float(row["odds"]) for row in data["market"] if row["name"] == candidate)
    market_p = probabilities[candidate]
    edge = p - market_p
    b = odds - 1
    full_kelly = (b * p - (1 - p)) / b
    if edge < min_edge:
        return fail("edge is below the minimum threshold", model_probability=p, fair_market_probability=market_p, edge=edge)
    if full_kelly <= 0:
        return fail("Kelly value is not positive", full_kelly=full_kelly)
    cap = min(total * SINGLE_CAP, total * DAILY_CAP - daily_used, pool)
    stake = min(pool * full_kelly * 0.25, cap)
    return {
        "decision": "PAPER_TRADE_ELIGIBLE",
        "warning": "Simulation only. A positive edge does not guarantee profit.",
        "candidate": candidate,
        "odds": odds,
        "model_probability": round(p, 6),
        "fair_market_probability": round(market_p, 6),
        "bookmaker_overround": round(overround, 6),
        "edge": round(edge, 6),
        "quarter_kelly_stake": round(stake, 2),
        "stake_cap": round(cap, 2),
    }


def backtest(path, total):
    equity = float(total)
    peak = equity
    max_drawdown = 0.0
    total_staked = 0.0
    pnl = 0.0
    brier = []
    clv = []
    rows = 0
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            p, odds, outcome = float(row["model_probability"]), float(row["odds"]), int(row["outcome"])
            if not (0 < p < 1 and odds > 1 and outcome in (0, 1)):
                continue
            implied = 1 / odds
            edge = p - implied
            b = odds - 1
            kelly = max(0.0, (b * p - (1 - p)) / b)
            stake = min(total * SINGLE_CAP, total * 0.10 * kelly * 0.25) if edge >= 0.05 else 0.0
            trade_pnl = stake * (odds - 1) if outcome else -stake
            equity += trade_pnl
            pnl += trade_pnl
            total_staked += stake
            peak = max(peak, equity)
            max_drawdown = max(max_drawdown, (peak - equity) / peak if peak else 0.0)
            brier.append((p - outcome) ** 2)
            if row.get("closing_odds"):
                closing = float(row["closing_odds"])
                if closing > 1:
                    clv.append((1 / closing) - implied)
            rows += 1
    result = {"rows": rows, "paper_pnl": round(pnl, 2), "ending_equity": round(equity, 2), "roi_on_staked": round(pnl / total_staked, 6) if total_staked else None, "brier_score": round(sum(brier) / len(brier), 6) if brier else None, "max_drawdown": round(max_drawdown, 6), "average_clv_probability": round(sum(clv) / len(clv), 6) if clv else None}
    print(json.dumps(result, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description="Simulation-only risk manager")
    sub = parser.add_subparsers(dest="command", required=True)
    evaluate_parser = sub.add_parser("evaluate")
    evaluate_parser.add_argument("--input", required=True)
    backtest_parser = sub.add_parser("backtest")
    backtest_parser.add_argument("--csv", required=True)
    backtest_parser.add_argument("--total-capital", required=True, type=float)
    args = parser.parse_args()
    if args.command == "evaluate":
        with Path(args.input).open(encoding="utf-8") as handle:
            result = evaluate(json.load(handle))
            if result["decision"] != "SKIP":
                print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        backtest(args.csv, args.total_capital)


if __name__ == "__main__":
    main()
