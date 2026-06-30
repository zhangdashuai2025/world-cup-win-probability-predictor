---
name: world-cup-risk-manager
description: Evaluate World Cup betting or prediction ideas as simulation-only probability trades with strict capital protection, de-vigged market probabilities, conservative fractional-Kelly sizing, stop-loss checks, and CSV backtests. Use when asked to assess a World Cup market, calculate a safe hypothetical stake, decide whether to skip a bet, or review model calibration and drawdown. Never place bets or connect to betting accounts.
---

# World Cup Risk Manager / 世界杯风险管理器

Use this skill only for analysis, paper trading, and historical evaluation.

本 skill 仅用于分析、纸面模拟和历史评估。

Do not place, automate, or instruct the user to place a wager.

不要下注、不要自动下注，也不要接入投注平台。

Treat every recommendation as hypothetical and subject to local law.

所有输出都应视为模拟建议，并且必须遵守当地法律。

## Workflow / 工作流

1. Collect market odds, model probability, capital figures, and data-quality caveats.
   - 收集市场赔率、模型概率、本金规模和数据质量限制。
2. Convert complete mutually exclusive markets into de-vigged probabilities.
   - 对完整互斥市场进行去水，得到市场公平概率。
3. Compare model probability with de-vigged market probability.
   - 比较模型概率与去水后的市场概率。
4. Return `SKIP` unless all gates pass: reliable inputs, minimum edge, positive Kelly value, drawdown limits, and no critical event risk.
   - 只有在输入可靠、优势达标、凯利为正、回撤未触发且无重大风险时才允许输出模拟仓位，否则返回 `SKIP`。
5. If eligible, report a hypothetical fractional-Kelly stake capped by portfolio rules.
   - 如果通过门槛，只输出受仓位上限约束的分数凯利模拟仓位。
6. After settlement, record the result and review calibration, expected value, drawdown, and ROI.
   - 赛后记录结果，并复盘校准、期望值、回撤和收益率。

## Default capital rules / 默认本金规则

- Keep 90%-95% of total capital outside the event risk pool.
  - 90%-95% 的总本金不进入赛事风险池。
- Set the risk pool to 5%-10% of total capital.
  - 赛事风险池只占总本金的 5%-10%。
- Cap one simulated trade at 0.25% of total capital.
  - 单笔模拟交易不超过总本金的 0.25%。
- Cap one simulated day at 0.75% of total capital.
  - 单日模拟风险不超过总本金的 0.75%。
- Stop the tournament simulation at a 3% total-capital drawdown.
  - 赛事累计回撤达到总本金 3% 时停止模拟入场。
- Require at least 5 percentage points of edge after de-vigging.
  - 去水后模型优势至少需要 5 个百分点。
- Prefer liquid 1X2, handicap, and totals markets.
  - 优先使用流动性较好的胜平负、让球和总进球市场。
- Reject exact-score staking by default; exact scores are explanatory unless explicitly validated.
  - 默认拒绝精确比分主仓；除非单独验证，否则比分只用于解释。

## Core commands / 核心命令

### Import World Cup data / 导入世界杯数据

```powershell
python scripts/import_worldcup.py --source <unzipped-worldcup-folder> --output data/world_cup_matches.csv --fixtures-output data/fixtures_2026.csv --audit data/import_audit.json
```

English: Settled matches become historical data; future fixtures are kept separate.

中文：已赛比赛进入历史数据；未来赛程单独保存，不得污染训练集。

### Calculate Elo / 计算 Elo

```powershell
python scripts/calculate_elo.py --input <results.csv> --pre-match-output data/pre_match_elo.csv --ratings-output data/current_elo.csv --as-of 2026-06-23
```

English: The calculator records ratings before each match and excludes future fixtures.

中文：计算器记录每场赛前评分，并排除未赛/未来比赛。

### Generate probabilities / 生成概率

```powershell
python scripts/score_model.py --matches data/world_cup_matches.csv --fixtures data/fixtures_2026.csv --elo data/current_elo.csv --model-output data/match_model.csv --score-output data/score_probabilities.csv --as-of 2026-06-23
```

English: Outputs expected goals, 1X2 probabilities, and exact-score probabilities.

中文：输出预期进球、胜平负概率和精确比分概率。

### Validate the model / 验证模型

```powershell
python scripts/validate_model.py --results <results.csv> --pre-elo data/pre_match_elo.csv --summary-output data/backtest_summary.csv --calibration-output data/calibration.csv --validation-start 2010-01-01
```

English: Validation is diagnostic; it does not unlock staking by itself.

中文：验证只用于诊断，本身不自动解锁仓位建议。

### Evaluate a candidate / 评估候选交易

```powershell
python scripts/risk_manager.py evaluate --input candidate.json
```

English: The candidate JSON must include a complete market, candidate selection, capital, model probability, and data quality.

中文：候选 JSON 必须包含完整市场、候选选项、本金、模型概率和数据质量。

### Backtest settled records / 回测已结算记录

```powershell
python scripts/risk_manager.py backtest --csv settled.csv --total-capital 100000
```

English: Backtests should be interpreted together with calibration and drawdown.

中文：回测必须结合校准结果和回撤一起解读。

## Interpretation / 结果解读

- Positive expected value is not a promise of profit.
  - 正期望不等于保证盈利。
- `SKIP` is the intended default result for weak or incomplete markets.
  - 对于弱信号或数据不完整的市场，`SKIP` 是正常结果。
- A single tournament ROI is not proof of skill.
  - 单届赛事收益率不能证明模型有效。
- Do not hedge blindly; account for vig, execution, and market completeness.
  - 不要盲目对冲；必须考虑水位、执行和市场完整性。

