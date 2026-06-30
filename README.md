# World Cup Risk Manager / 世界杯概率与本金保护模拟系统

This Codex skill evaluates World Cup match markets as simulation-only probability trades. It imports historical results, builds local Elo-style ratings, estimates score probabilities, de-vigs odds, and applies conservative capital protection rules.

这个项目用于把世界杯赔率分析变成可审计的模拟系统：导入赛果、计算本地 Elo、生成比分概率、比较去水赔率，并用严格仓位规则控制回撤。

## Safety / 风险边界

- This project does not place bets, connect to betting accounts, or guarantee profit.
- Exact-score outputs are explanatory by default and should not unlock staking by themselves.
- The intended default result is `SKIP` when odds, Elo, validation, or paper-tracking gates are incomplete.
- 本项目只做模拟分析，不自动下注、不承诺盈利；数据不足时默认空仓。

## Main workflow / 主要流程

```powershell
python scripts/import_worldcup.py --source <openfootball-worldcup-folder> --output data/world_cup_matches.csv --fixtures-output data/fixtures_2026.csv --audit data/import_audit.json
python scripts/calculate_elo.py --input <international_results.csv> --pre-match-output data/pre_match_elo.csv --ratings-output data/current_elo.csv --as-of 2026-06-23
python scripts/score_model.py --matches data/world_cup_matches.csv --fixtures data/fixtures_2026.csv --elo data/current_elo.csv --model-output data/match_model.csv --score-output data/score_probabilities.csv --as-of 2026-06-23
python scripts/validate_model.py --results <international_results.csv> --pre-elo data/pre_match_elo.csv --summary-output data/backtest_summary.csv --calibration-output data/calibration.csv --validation-start 2010-01-01
```

## Included components / 包含内容

- `SKILL.md`: Codex skill instructions / Codex skill 使用说明
- `scripts/`: import, Elo, scoring, validation, and staking helpers / 数据导入、Elo、预测、验证和仓位脚本
- `references/`: input schema notes / 输入格式说明
- `reports/`: manually curated prediction settlement logs / 人工整理的预测复盘

## Open-source note / 开源说明

Generated data, workbooks, odds snapshots, and temporary web-cache files are intentionally ignored by `.gitignore`. If you publish this repo, keep private odds API keys, account credentials, and proprietary data outside the repository.

生成数据、工作簿、赔率快照和临时网页缓存默认不入库。请不要把 API key、账户信息或版权受限数据提交到 GitHub。

