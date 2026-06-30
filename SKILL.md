---
name: world-cup-risk-manager
description: Evaluate World Cup betting or prediction ideas as simulation-only probability trades with strict capital protection, de-vigged market probabilities, conservative fractional-Kelly sizing, stop-loss checks, and CSV backtests. Use when asked to assess a World Cup market, calculate a safe hypothetical stake, decide whether to skip a bet, or review model calibration and drawdown. Never place bets or connect to betting accounts.
---

# World Cup Risk Manager

Use this skill only for analysis, paper trading, and historical evaluation. Do not place, automate, or instruct the user to place a wager. Treat every recommendation as hypothetical and subject to local law.

## Workflow

1. Collect the market odds, the model probability, capital figures, and any lineup or data-quality caveats.
2. Convert a full market's odds into de-vigged probabilities. Do not compare a model probability to raw bookmaker implied probability.
3. Run `scripts/risk_manager.py evaluate`.
4. Return `SKIP` unless all gates pass: reliable inputs, at least the configured edge, positive Kelly value, daily and tournament loss budgets intact, and no critical event risk.
5. If eligible, report a hypothetical quarter-Kelly stake capped by the portfolio rules. Never override the cap because a match feels certain.
6. After settlement, add the record to a CSV and run `backtest`. Review calibration, closing-line value when available, maximum drawdown, and ROI together.

## Default capital rules

- Keep 90–95% of total capital outside the event risk pool.
- Set the risk pool to 5–10% of total capital.
- Cap one simulated trade at 0.25% of total capital.
- Cap a day at 0.75% of total capital and halt a tournament at a 3% total-capital drawdown.
- Require model edge of at least 5 percentage points after de-vigging.
- Prefer liquid 1X2, handicap, or totals markets. Reject parlays and exact-score markets by default.

## Commands

Import an `openfootball/worldcup` download and build the Excel workbook:

```powershell
python scripts/import_worldcup.py --source <unzipped-worldcup-folder> --output data/world_cup_matches.csv --fixtures-output data/fixtures_2026.csv --audit data/import_audit.json
node scripts/build_workbook.mjs <workspace-root> outputs/world_cup_risk_manager.xlsx
```

Import scheduled 2026 matches into `Fixtures_2026` only. Never mix those rows into `Raw_WC` training data or backtests. The workbook remains locked to `SKIP` until a complete historical Elo input is supplied in `Raw_Elo` and validation gates have passed.

Build Elo locally from global international results without depending on external rating websites:

```powershell
python scripts/calculate_elo.py --input <results.csv> --pre-match-output data/pre_match_elo.csv --ratings-output data/current_elo.csv --as-of 2026-06-23
```

The calculator records ratings before each match and excludes unplayed/future fixtures. Elo availability alone never unlocks a stake; model validation and complete odds remain required.

Generate simulation-only fixture probabilities from the settled World Cup rows,
scheduled fixtures, and local Elo:

```powershell
python scripts/score_model.py --matches data/world_cup_matches.csv --fixtures data/fixtures_2026.csv --elo data/current_elo.csv --model-output data/match_model.csv --score-output data/score_probabilities.csv --as-of 2026-06-23
```

`score_model.py` writes expected goals, 1X2 probabilities, and exact-score
probabilities for explanation. It must not be used as a staking signal by
itself: odds snapshots, de-vigging, rolling validation, and paper tracking must
still pass before any simulated stake can be marked eligible.

Run a diagnostic rolling validation from the global results CSV and pre-match
Elo:

```powershell
python scripts/validate_model.py --results <results.csv> --pre-elo data/pre_match_elo.csv --summary-output data/backtest_summary.csv --calibration-output data/calibration.csv --validation-start 2010-01-01
```

The validation output is diagnostic only. It can show whether the model has a
usable signal, but it does not unlock staking without complete odds snapshots,
positive de-vigged edge, positive CLV/paper tracking, and all drawdown gates.

Optimize a capital-protection staking template with an explicit no-loss
probability target:

```powershell
python scripts/optimize_betting_model.py --results <results.csv> --pre-elo data/pre_match_elo.csv --summary-output data/betting_model_optimization.csv --trades-output data/betting_model_trades.csv --capital 100 --validation-start 2010-01-01 --target-no-loss-probability 0.80 --min-trades 100
```

If historical bookmaker odds are not supplied, this optimizer uses a synthetic
Elo-market proxy and marks the result `SYNTHETIC_ODDS_ONLY` with
`paper_trade_status=LOCKED_REAL_ODDS_REQUIRED`. The output can rank staking
templates, but it is not a real betting edge and must not unlock stakes by
itself.

Run a two-of-three 1X2 Dutch hedge simulation. This model covers two outcomes
and leaves one outcome uncovered, e.g. `home+away` while skipping `draw`:

```powershell
python scripts/dutch_hedge_model.py --match-model data/match_model.csv --results <results.csv> --pre-elo data/pre_match_elo.csv --fixtures-output data/dutch_hedge_fixtures.csv --summary-output data/dutch_hedge_summary.csv --threshold-output data/dutch_hedge_thresholds.csv --capital 200 --match-exposure-fraction 1.0 --home-odds 2.5 --draw-odds 2.5 --away-odds 2.5 --objective highest_win_rate
```

For equal odds of 2.5 and full 200 capital exposure, covering two outcomes
creates +50 if a covered outcome lands and -200 if the omitted outcome lands.
The break-even hit rate is therefore 80%. This is a high-tail-risk model and
must be labelled `ODDS_ASSUMPTION_ONLY` unless real odds are supplied.

Import Football-Data World Cup real odds and validate the two-of-three hedge
against real historical prices:

```powershell
python scripts/import_football_data_odds.py --input <WorldCup2026_football_data.xlsx> --output data/worldcup_true_odds.csv
python scripts/true_odds_dutch_model.py --odds data/worldcup_true_odds.csv --results <results.csv> --pre-elo data/pre_match_elo.csv --summary-output data/true_odds_dutch_summary.csv --trades-output data/true_odds_dutch_trades.csv --capital 200 --validation-start 2014-01-01 --train-sheets WorldCup2014,WorldCup2018,WorldCup2022 --test-sheets WorldCup2026
```

Do not select parameters on the same matches used for evaluation. Prefer
train/test split by tournament sheet. If the test set has fewer than 20 trades,
label the result as diagnostic and keep `paper_trade_status` locked.

Run the flexible real-odds optimizer. It may choose one, two, or three 1X2
outcomes and scale exposure, but it still excludes exact-score markets unless a
real historical correct-score odds CSV is supplied:

```powershell
python scripts/flexible_real_odds_optimizer.py --odds data/worldcup_true_odds.csv --results <results.csv> --pre-elo data/pre_match_elo.csv --summary-output data/flexible_real_odds_summary.csv --trades-output data/flexible_real_odds_trades.csv --capital 200 --train-before 2025-01-01 --test-from 2025-01-01 --target-no-loss-probability 0.80 --max-drawdown 0.03 --min-test-trades 20
```

If no configuration reaches the no-loss and drawdown constraints on the
out-of-sample test set, the correct output is `SKIP_VALIDATION_FAILED`, not a
forced staking plan.

Run the max-odds arbitrage screen. This uses `H-Max/D-Max/A-Max` and covers all
1X2 outcomes when the reciprocal sum is below 1:

```powershell
python scripts/arbitrage_optimizer.py --odds data/worldcup_true_odds.csv --summary-output data/arbitrage_summary.csv --trades-output data/arbitrage_trades.csv --capital 200 --exposure-fraction 1.0
```

This is not a predictive model. It is only executable if the user can actually
obtain all max prices simultaneously across legal books, with sufficient limits
and without odds cancellation or delay. Keep live recommendations locked until
current odds snapshots confirm the same inequality.

Evaluate a candidate from a JSON file:

```powershell
python scripts/risk_manager.py evaluate --input candidate.json
```

The JSON needs a `market` with all mutually exclusive selections and a `candidate` selection name. Example fields: `total_capital`, `risk_pool`, `daily_risk_used`, `tournament_loss`, `model_probability`, `min_edge`, and `data_quality` (`high`, `medium`, or `low`). See `references/input_schema.md`.

Backtest a settled CSV:

```powershell
python scripts/risk_manager.py backtest --csv settled.csv --total-capital 100000
```

See `references/input_schema.md` for file formats and metric definitions.

## Interpretation

- A positive expected value is not a promise of profit.
- A `SKIP` result is the intended outcome for most markets.
- Do not treat a single tournament's ROI as proof of skill. Require a sufficiently large historical sample and calibration that survives out-of-sample testing.
- Do not create a hedge by blindly betting both sides; account for vig and use only mathematically verified, legal structures.
