#!/usr/bin/env python3
"""Generate simulation-only World Cup match and scoreline probabilities.

This script intentionally stops before any staking decision. It produces model
probabilities that can later be compared with complete, legal odds snapshots by
the risk manager.
"""

from __future__ import annotations

import argparse
import csv
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def poisson_pmf(lam: float, k: int) -> float:
    return math.exp(-lam) * (lam**k) / math.factorial(k)


def fit_world_cup_goal_model(matches: list[dict[str, str]]) -> dict[str, float]:
    """Fit a small, auditable Poisson model from settled World Cup matches.

    We use only aggregate historical scoring levels and a simple Elo sensitivity
    parameter. This is deliberately transparent rather than overfit.
    """

    settled = []
    for row in matches:
        try:
            hg = int(row["home_goals"])
            ag = int(row["away_goals"])
            year = int(row["cup_year"])
        except (KeyError, TypeError, ValueError):
            continue
        if year > 2026:
            continue
        settled.append((year, hg, ag))

    if not settled:
        return {
            "neutral_team_goals": 1.28,
            "host_advantage_goals": 0.12,
            "elo_goal_beta": 0.20,
            "fit_matches": 0,
        }

    # Decay older tournaments without deleting them. Recent tournament football
    # is lower scoring than the early World Cups, so this matters a lot.
    weighted_total = total_weight = 0.0
    latest_year = max(year for year, _, _ in settled)
    for year, hg, ag in settled:
        weight = 0.5 ** max(0, latest_year - year) / 24.0
        weighted_total += weight * (hg + ag)
        total_weight += weight

    base_total = weighted_total / total_weight

    # Keep the fitted surface sane for small samples and odd historical eras.
    base_total = min(max(base_total, 1.90), 3.10)

    return {
        "neutral_team_goals": round(base_total / 2.0, 4),
        "host_advantage_goals": 0.12,
        "elo_goal_beta": 0.22,
        "fit_matches": len(settled),
    }


def host_advantage_goals(team: str, venue: str, configured_advantage: float) -> float:
    team = normalize_team_name(team)
    venue_l = venue.lower()
    if team == "Mexico" and any(x in venue_l for x in ["mexico city", "monterrey", "guadalajara"]):
        return configured_advantage
    if team == "Canada" and any(x in venue_l for x in ["vancouver", "toronto"]):
        return configured_advantage
    if team == "United States" and any(
        x in venue_l
        for x in [
            "los angeles",
            "inglewood",
            "seattle",
            "san francisco",
            "santa clara",
            "dallas",
            "arlington",
            "houston",
            "atlanta",
            "miami",
            "boston",
            "foxborough",
            "new york",
            "new jersey",
            "philadelphia",
            "kansas city",
        ]
    ):
        return configured_advantage
    return 0.0


def normalize_team_name(name: str) -> str:
    aliases = {
        "USA": "United States",
        "Czech Republic": "Czechia",
        "South Korea": "South Korea",
        "Bosnia & Herzegovina": "Bosnia and Herzegovina",
    }
    return aliases.get(name.strip(), name.strip())


def load_elo(path: Path) -> dict[str, float]:
    ratings: dict[str, float] = {}
    for row in read_csv(path):
        try:
            ratings[normalize_team_name(row["team"])] = float(row["elo_rating"])
        except (KeyError, TypeError, ValueError):
            continue
    return ratings


def score_distribution(lambda_home: float, lambda_away: float, max_goals: int) -> tuple[list[dict[str, float]], float]:
    rows: list[dict[str, float]] = []
    captured = 0.0
    for hg in range(max_goals + 1):
        ph = poisson_pmf(lambda_home, hg)
        for ag in range(max_goals + 1):
            prob = ph * poisson_pmf(lambda_away, ag)
            captured += prob
            rows.append({"home_goals": hg, "away_goals": ag, "probability": prob})
    return rows, captured


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--matches", required=True, type=Path)
    ap.add_argument("--fixtures", required=True, type=Path)
    ap.add_argument("--elo", required=True, type=Path)
    ap.add_argument("--model-output", required=True, type=Path)
    ap.add_argument("--score-output", required=True, type=Path)
    ap.add_argument("--as-of", default="2026-06-23")
    ap.add_argument("--max-goals", type=int, default=6)
    args = ap.parse_args()

    matches = read_csv(args.matches)
    fixtures = [row for row in read_csv(args.fixtures) if row.get("status") == "SCHEDULED"]
    elo = load_elo(args.elo)
    fit = fit_world_cup_goal_model(matches)
    imported_at = datetime.now(timezone.utc).isoformat()

    model_rows: list[dict[str, object]] = []
    score_rows: list[dict[str, object]] = []
    missing_elo: dict[str, int] = defaultdict(int)

    for fixture in fixtures:
        home_raw = fixture.get("home_team", "").strip()
        away_raw = fixture.get("away_team", "").strip()
        home = normalize_team_name(home_raw)
        away = normalize_team_name(away_raw)
        home_elo = elo.get(home)
        away_elo = elo.get(away)
        match_id = fixture.get("match_id", "")

        if home_elo is None or away_elo is None:
            if home_elo is None:
                missing_elo[home_raw] += 1
            if away_elo is None:
                missing_elo[away_raw] += 1
            model_rows.append({
                "match_id": match_id,
                "stage": fixture.get("stage", ""),
                "home_team": home_raw,
                "away_team": away_raw,
                "home_elo": "" if home_elo is None else round(home_elo, 1),
                "away_elo": "" if away_elo is None else round(away_elo, 1),
                "lambda_home": "",
                "lambda_away": "",
                "home_win": "",
                "draw": "",
                "away_win": "",
                "model_status": "ELO_MISSING",
                "data_quality": "LOW",
                "notes": "Missing local Elo for at least one team; SKIP.",
                "as_of": args.as_of,
                "generated_at_utc": imported_at,
            })
            continue

        elo_diff = (home_elo - away_elo) / 400.0
        venue = fixture.get("venue", "")
        home_host_adv = host_advantage_goals(home_raw, venue, fit["host_advantage_goals"])
        away_host_adv = host_advantage_goals(away_raw, venue, fit["host_advantage_goals"])
        home_lam = fit["neutral_team_goals"] * math.exp(fit["elo_goal_beta"] * elo_diff) + home_host_adv
        away_lam = fit["neutral_team_goals"] * math.exp(-fit["elo_goal_beta"] * elo_diff) + away_host_adv
        home_lam = min(max(home_lam, 0.25), 3.50)
        away_lam = min(max(away_lam, 0.25), 3.50)

        dist, captured = score_distribution(home_lam, away_lam, args.max_goals)
        home_win = sum(r["probability"] for r in dist if r["home_goals"] > r["away_goals"])
        draw = sum(r["probability"] for r in dist if r["home_goals"] == r["away_goals"])
        away_win = sum(r["probability"] for r in dist if r["home_goals"] < r["away_goals"])
        other = max(0.0, 1.0 - captured)

        model_rows.append({
            "match_id": match_id,
            "stage": fixture.get("stage", ""),
            "home_team": home_raw,
            "away_team": away_raw,
            "home_elo": round(home_elo, 1),
            "away_elo": round(away_elo, 1),
            "lambda_home": round(home_lam, 4),
            "lambda_away": round(away_lam, 4),
            "home_win": round(home_win, 6),
            "draw": round(draw, 6),
            "away_win": round(away_win, 6),
            "model_status": "MODEL_READY_ODDS_REQUIRED",
            "data_quality": "MEDIUM",
            "notes": f"Neutral Poisson model; host_adv={home_host_adv:.2f}/{away_host_adv:.2f}; fit_matches={fit['fit_matches']}; no stake without odds/backtest gate.",
            "as_of": args.as_of,
            "generated_at_utc": imported_at,
        })

        for r in dist:
            score_rows.append({
                "match_id": match_id,
                "home_team": home_raw,
                "away_team": away_raw,
                "scoreline": f"{r['home_goals']}-{r['away_goals']}",
                "probability": round(r["probability"], 8),
                "model_status": "MODEL_READY_ODDS_REQUIRED",
                "betting_status": "SKIP",
                "note": "Exact-score probabilities are explanatory only; no exact-score staking.",
            })
        score_rows.append({
            "match_id": match_id,
            "home_team": home_raw,
            "away_team": away_raw,
            "scoreline": f"Other >{args.max_goals}",
            "probability": round(other, 8),
            "model_status": "MODEL_READY_ODDS_REQUIRED",
            "betting_status": "SKIP",
            "note": "Tail probability outside score grid.",
        })

    write_csv(
        args.model_output,
        model_rows,
        [
            "match_id",
            "stage",
            "home_team",
            "away_team",
            "home_elo",
            "away_elo",
            "lambda_home",
            "lambda_away",
            "home_win",
            "draw",
            "away_win",
            "model_status",
            "data_quality",
            "notes",
            "as_of",
            "generated_at_utc",
        ],
    )
    write_csv(
        args.score_output,
        score_rows,
        ["match_id", "home_team", "away_team", "scoreline", "probability", "model_status", "betting_status", "note"],
    )

    print(
        {
            "fixtures": len(fixtures),
            "model_rows": len(model_rows),
            "score_rows": len(score_rows),
            "fit": fit,
            "missing_elo": dict(sorted(missing_elo.items())),
        }
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
