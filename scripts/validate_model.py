#!/usr/bin/env python3
"""Rolling validation for the simulation-only World Cup probability model."""

from __future__ import annotations

import argparse
import csv
import math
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


def probs_from_poisson(home_lam: float, away_lam: float, max_goals: int = 6) -> tuple[float, float, float]:
    home = draw = away = 0.0
    captured = 0.0
    for hg in range(max_goals + 1):
        ph = poisson_pmf(home_lam, hg)
        for ag in range(max_goals + 1):
            p = ph * poisson_pmf(away_lam, ag)
            captured += p
            if hg > ag:
                home += p
            elif hg == ag:
                draw += p
            else:
                away += p
    # Put the tiny tail on the side suggested by expected goal difference.
    tail = max(0.0, 1.0 - captured)
    if home_lam > away_lam:
        home += tail
    elif away_lam > home_lam:
        away += tail
    else:
        draw += tail
    total = home + draw + away
    return home / total, draw / total, away / total


def parse_bool(value: str) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes"}


def outcome(home_score: int, away_score: int) -> tuple[int, int, int, str]:
    if home_score > away_score:
        return 1, 0, 0, "home"
    if home_score == away_score:
        return 0, 1, 0, "draw"
    return 0, 0, 1, "away"


def summarize(rows: list[dict[str, object]], scope: str) -> dict[str, object]:
    if not rows:
        return {
            "scope": scope,
            "predictions": 0,
            "brier_score": "",
            "log_loss": "",
            "accuracy": "",
            "avg_confidence": "",
            "calibration_note": "NO DATA",
            "gate_status": "LOCKED",
        }
    brier = sum(float(r["brier"]) for r in rows) / len(rows)
    log_loss = sum(float(r["log_loss"]) for r in rows) / len(rows)
    accuracy = sum(int(r["correct"]) for r in rows) / len(rows)
    confidence = sum(float(r["confidence"]) for r in rows) / len(rows)
    # Conservative gate: this workbook still requires odds, CLV, and paper sample.
    return {
        "scope": scope,
        "predictions": len(rows),
        "brier_score": round(brier, 6),
        "log_loss": round(log_loss, 6),
        "accuracy": round(accuracy, 6),
        "avg_confidence": round(confidence, 6),
        "calibration_note": "DIAGNOSTIC_ONLY",
        "gate_status": "LOCKED_ODDS_AND_PAPER_REQUIRED",
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True, type=Path)
    ap.add_argument("--pre-elo", required=True, type=Path)
    ap.add_argument("--summary-output", required=True, type=Path)
    ap.add_argument("--calibration-output", required=True, type=Path)
    ap.add_argument("--validation-start", default="2010-01-01")
    ap.add_argument("--elo-beta", type=float, default=0.22)
    ap.add_argument("--home-advantage-goals", type=float, default=0.10)
    args = ap.parse_args()

    results = read_csv(args.results)
    pre_elo = read_csv(args.pre_elo)
    start = date.fromisoformat(args.validation_start)

    history_totals: deque[float] = deque(maxlen=2500)
    prediction_rows: list[dict[str, object]] = []
    bins: dict[str, list[int]] = defaultdict(lambda: [0, 0])

    for result, elo in zip(results, pre_elo):
        try:
            d = date.fromisoformat(result["date"])
            hs = int(float(result["home_score"]))
            a_s = int(float(result["away_score"]))
            home_elo = float(elo["home_elo_pre"])
            away_elo = float(elo["away_elo_pre"])
        except (KeyError, TypeError, ValueError):
            continue

        if d >= start and len(history_totals) >= 200:
            neutral_team_goals = min(max((sum(history_totals) / len(history_totals)) / 2.0, 0.95), 1.65)
            elo_diff = (home_elo - away_elo) / 400.0
            listed_home_adv = 0.0 if parse_bool(result.get("neutral", "")) else args.home_advantage_goals
            home_lam = neutral_team_goals * math.exp(args.elo_beta * elo_diff) + listed_home_adv
            away_lam = neutral_team_goals * math.exp(-args.elo_beta * elo_diff)
            ph, pd, pa = probs_from_poisson(home_lam, away_lam)
            yh, yd, ya, actual = outcome(hs, a_s)
            brier = (ph - yh) ** 2 + (pd - yd) ** 2 + (pa - ya) ** 2
            prob_actual = {"home": ph, "draw": pd, "away": pa}[actual]
            pred = max([("home", ph), ("draw", pd), ("away", pa)], key=lambda x: x[1])
            confidence = pred[1]
            correct = int(pred[0] == actual)
            bucket = f"{int(confidence * 10) / 10:.1f}-{int(confidence * 10) / 10 + 0.1:.1f}"
            bins[bucket][0] += correct
            bins[bucket][1] += 1
            prediction_rows.append({
                "date": result["date"],
                "tournament": result.get("tournament", ""),
                "home_team": result.get("home_team", ""),
                "away_team": result.get("away_team", ""),
                "home_win": ph,
                "draw": pd,
                "away_win": pa,
                "actual": actual,
                "predicted": pred[0],
                "correct": correct,
                "confidence": confidence,
                "brier": brier,
                "log_loss": -math.log(max(prob_actual, 1e-9)),
            })

        history_totals.append(float(hs + a_s))

    world_cup_rows = [r for r in prediction_rows if r["tournament"] == "FIFA World Cup"]
    summary_rows = [
        summarize(prediction_rows, f"all_international_since_{args.validation_start}"),
        summarize(world_cup_rows, f"fifa_world_cup_since_{args.validation_start}"),
    ]
    write_csv(
        args.summary_output,
        summary_rows,
        ["scope", "predictions", "brier_score", "log_loss", "accuracy", "avg_confidence", "calibration_note", "gate_status"],
    )
    calibration_rows = []
    for bucket, (correct, total) in sorted(bins.items()):
        calibration_rows.append({
            "confidence_bucket": bucket,
            "predictions": total,
            "empirical_accuracy": round(correct / total, 6) if total else "",
            "note": "Diagnostic bucket; not a trading gate by itself.",
        })
    write_csv(args.calibration_output, calibration_rows, ["confidence_bucket", "predictions", "empirical_accuracy", "note"])
    print({"summary": summary_rows, "calibration_buckets": len(calibration_rows)})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
