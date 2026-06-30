# World Cup Win Probability Predictor / 世界杯胜率预测与风控模拟器

World Cup Win Probability Predictor is a Codex skill and script toolkit for simulation-only World Cup probability analysis. It estimates match probabilities, compares them with odds snapshots, and applies conservative capital protection rules.

世界杯胜率预测与风控模拟器是一套 Codex skill 与脚本工具，用于世界杯概率分析的模拟研究。它会估算比赛概率、与赔率快照对比，并应用保守的本金保护规则。

## What this project does / 本项目能做什么

- Import historical World Cup results and fixture snapshots.
  - 导入历届世界杯赛果和赛程快照。
- Build local national-team Elo ratings from international results.
  - 基于国际比赛结果计算本地国家队 Elo 评分。
- Estimate 1X2, handicap, total-goals, and exact-score probabilities.
  - 估算胜平负、让球、总进球和精确比分概率。
- Compare model probabilities with manually provided odds snapshots.
  - 将模型概率与手动导入的赔率快照进行比较。
- Calculate de-vigged market probabilities, edge, expected value, and conservative stake sizes.
  - 计算去水市场概率、模型优势、期望值和保守仓位。
- Produce audit-friendly reports and prediction settlement logs.
  - 输出可审计的报告和预测复盘记录。

## What this project does not do / 本项目不会做什么

- It does not place bets or connect to betting accounts.
  - 不会自动下注，也不会连接任何投注平台账户。
- It does not guarantee profit or principal protection.
  - 不承诺盈利，也不承诺本金不亏。
- It does not treat exact-score probabilities as default staking signals.
  - 默认不会把精确比分概率作为主仓下注信号。
- It does not silently replace data sources when required inputs are missing.
  - 必要数据缺失时不会静默替换数据源。

## Repository structure / 仓库结构

| Path | English | 中文 |
|---|---|---|
| `SKILL.md` | Codex skill instructions | Codex skill 使用说明 |
| `scripts/` | Import, Elo, model, validation, and staking scripts | 数据导入、Elo、建模、验证和仓位脚本 |
| `references/` | Input schema and field notes | 输入格式和字段说明 |
| `reports/` | Prediction settlement and audit reports | 预测复盘和审计报告 |
| `example_candidate.json` | Example risk-manager input | 风控评估输入示例 |
| `example_settled.csv` | Example settled prediction CSV | 已结算预测 CSV 示例 |

## Installation / 安装

```powershell
git clone https://github.com/zhangdashuai2025/world-cup-win-probability-predictor.git
cd world-cup-win-probability-predictor
python -m pip install -r requirements.txt
```

```text
English: Clone the repository and install the Python dependencies.
中文：克隆仓库后安装 Python 依赖。
```

## English quick start

1. Prepare three local inputs:
   - historical World Cup results,
   - global international match results for Elo calculation,
   - manual odds snapshots from a legal odds source.
2. Run the import script to separate settled matches from future fixtures.
3. Run the Elo calculator to create pre-match and current ratings.
4. Run the scoring model to create win/draw/loss and exact-score probabilities.
5. Run validation and risk evaluation before treating any output as paper-trade eligible.
6. Review the settlement workbook in `reports/` to see how prior predictions were evaluated.

Important: this is not a betting bot. It is a research and paper-trading tool. If the model, odds, or validation gates are incomplete, the correct decision is `SKIP`.

## 中文快速开始

1. 准备三类本地输入：
   - 世界杯历史赛果；
   - 用于计算 Elo 的全球国家队比赛结果；
   - 来自合法赔率来源的手动赔率快照。
2. 运行导入脚本，把已赛比赛和未来赛程分开。
3. 运行 Elo 计算器，生成赛前 Elo 和当前 Elo。
4. 运行比分模型，生成胜平负概率和精确比分概率。
5. 在输出任何纸面模拟仓位前，先运行验证和风控评估。
6. 查看 `reports/` 里的复盘 Excel，了解之前的预测如何判定成功或失败。

重要：这不是自动下注机器人，而是研究和纸面模拟工具。如果模型、赔率或验证门槛不完整，正确结果就是 `SKIP`。

## Data inputs / 数据输入

| Input | English | 中文 |
|---|---|---|
| World Cup results | Historical World Cup matches, preferably from `openfootball/worldcup` | 世界杯历史赛果，推荐使用 `openfootball/worldcup` |
| International results | A CSV with `date`, `home_team`, `away_team`, `home_score`, `away_score`, `tournament` | 国际比赛结果 CSV，至少包含日期、主队、客队、比分和赛事 |
| Odds snapshots | Manual legal odds snapshots for 1X2, handicap, totals, and optional score markets | 手动导入的合法赔率快照，包括胜平负、让球、总进球和可选比分 |

## Basic workflow / 基本流程

### 1. Import World Cup data / 导入世界杯数据

```powershell
python scripts/import_worldcup.py --source <openfootball-worldcup-folder> --output data/world_cup_matches.csv --fixtures-output data/fixtures_2026.csv --audit data/import_audit.json
```

English: Settled matches go into historical data; scheduled fixtures go into `fixtures_2026.csv` and must not be used for training.

中文：已赛比赛进入历史数据；未赛赛程进入 `fixtures_2026.csv`，不得混入训练集。

### 2. Calculate local Elo / 计算本地 Elo

```powershell
python scripts/calculate_elo.py --input <international_results.csv> --pre-match-output data/pre_match_elo.csv --ratings-output data/current_elo.csv --as-of 2026-06-23
```

English: Elo is calculated before each match to avoid using future information.

中文：Elo 按赛前滚动计算，避免把未来信息泄露到过去预测中。

### 3. Generate match probabilities / 生成比赛概率

```powershell
python scripts/score_model.py --matches data/world_cup_matches.csv --fixtures data/fixtures_2026.csv --elo data/current_elo.csv --model-output data/match_model.csv --score-output data/score_probabilities.csv --as-of 2026-06-23
```

English: The model outputs expected goals, 1X2 probabilities, and exact-score probabilities.

中文：模型输出预期进球、胜平负概率和精确比分概率。

### 4. Validate the model / 验证模型

```powershell
python scripts/validate_model.py --results <international_results.csv> --pre-elo data/pre_match_elo.csv --summary-output data/backtest_summary.csv --calibration-output data/calibration.csv --validation-start 2010-01-01
```

English: Validation is diagnostic. It does not unlock staking without odds snapshots, paper tracking, and drawdown gates.

中文：验证结果只用于诊断；没有赔率快照、纸面跟踪和回撤门槛时，不应输出实盘信号。

### 5. Evaluate a candidate market / 评估单个市场

```powershell
python scripts/risk_manager.py evaluate --input example_candidate.json
```

English: The risk manager checks edge, Kelly sizing, exposure caps, and skip reasons.

中文：风控器会检查优势、凯利仓位、风险上限和跳过原因。

## Capital protection defaults / 默认本金保护规则

| Rule | English | 中文 |
|---|---|---|
| Reserve | Keep 90%-95% of capital outside the risk pool | 90%-95% 本金不入场 |
| Risk pool | Use only 5%-10% as the event risk pool | 只使用 5%-10% 作为赛事风险池 |
| Single trade cap | Cap each simulated trade at 0.25% of total capital | 单笔模拟仓位不超过总本金 0.25% |
| Daily cap | Cap daily simulated risk at 0.75% of total capital | 单日模拟风险不超过总本金 0.75% |
| Tournament stop | Halt at 3% tournament drawdown | 赛事累计回撤 3% 后停止 |
| Minimum edge | Require at least 5 percentage points after de-vigging | 去水后模型优势至少 5 个百分点 |

## Reports / 报告

- `reports/prediction_settlement_2026-06-30.md`
  - English: Human-readable prediction settlement report with success/failure labels.
  - 中文：人工可读的预测复盘报告，包含成功/失败标记。
- `reports/prediction_settlement_2026-06-30.csv`
  - English: Machine-readable prediction settlement table.
  - 中文：机器可读的预测复盘表格。

## Responsible use / 负责任使用

English: This repository is for research, education, and paper-trading only. A positive expected value is not a promise of profit. Always obey local laws and never risk money you cannot afford to lose.

中文：本仓库仅用于研究、教育和纸面模拟。正期望不等于保证盈利。请遵守当地法律，不要投入无法承受损失的资金。
