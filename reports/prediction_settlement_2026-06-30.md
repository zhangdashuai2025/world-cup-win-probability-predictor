# 预测复盘统计 / Prediction Settlement Log

生成时间：2026-06-30  
口径：收益为正 = `SUCCESS`，收益为负 = `FAIL`，未核验赛果 = `PENDING`。  
注意：所有记录都是模拟下注复盘，不代表真实投注建议或收益承诺。

## 汇总

已核验 10 条预测，其中 7 条收益为正，3 条收益为负。

- 已核验总投入：109
- 已核验总回款：109.31
- 已核验净收益：+0.31
- 已核验成功率：70.00%
- 待核验：1 条

## 明细

| 比赛 | 策略 | 投入 | 赛果 | 回款 | 净收益 | 结论 |
|---|---|---:|---|---:|---:|---|
| 挪威 vs 法国 | 挪威胜+平+挪威+1平 | 10 | 挪威 1-4 法国 | 0.00 | -10.00 | FAIL |
| 克罗地亚 vs 加纳 | 主仓+小额比分 | 11 | 克罗地亚 2-1 加纳 | 0.00 | -11.00 | FAIL |
| 巴拿马 vs 英格兰 | 主仓+小额比分 | 11 | 巴拿马 0-2 英格兰 | 16.28 | +5.28 | SUCCESS |
| 哥伦比亚 vs 葡萄牙 | 主仓+小额比分 | 11 | 哥伦比亚 0-0 葡萄牙 | 12.29 | +1.29 | SUCCESS |
| 阿尔及利亚 vs 奥地利 | 主仓+小额总进球 | 11 | 阿尔及利亚 3-3 奥地利 | 8.50 | -2.50 | FAIL |
| 约旦 vs 阿根廷 | 主仓+小额比分 | 11 | 约旦 1-3 阿根廷 | 15.76 | +4.76 | SUCCESS |
| 南非 vs 加拿大 | 主仓+小额比分 | 11 | 南非 0-1 加拿大 | 13.12 | +2.12 | SUCCESS |
| 巴西 vs 日本 | 主仓+小额日本胜 | 11 | 巴西 2-1 日本 | 13.12 | +2.12 | SUCCESS |
| 巴西 vs 日本 更新 | 主仓+小额日本胜 | 11 | 巴西 2-1 日本 | 13.17 | +2.17 | SUCCESS |
| 德国 vs 巴拉圭 | 主仓+小额比分 | 11 | 德国 1-1 巴拉圭 | 17.07 | +6.07 | SUCCESS |
| 荷兰 vs 摩洛哥 | 主仓+小额比分 | 11 | 待赛/待核验 |  |  | PENDING |

## 复盘观察

1. 约旦 +2 平、南非 +1 平、巴西 -1 平、德国 -1 负等“让球覆盖强队不大胜”的结构表现较好。
2. 当前表格已统一口径：每场主策略按 10 元计算；如果有小额比分/尾部，则额外按 1 元计算。
3. 克罗地亚 vs 加纳说明：如果强队刚好赢 1 球，而策略只覆盖“不赢/对手胜/比分尾部”，会出现全损。
4. 精确比分和总进球尾部应继续作为极小仓位解释项，不宜作为主仓。
5. 待核验记录不计入成功率，等有可靠赛果后再追加结算。

## 已核验赛果来源

- Canada 1-0 South Africa：Guardian 报道，<https://www.theguardian.com/football/2026/jun/29/canada-south-africa-brazil-netherlands-world-cup>
- Brazil 2-1 Japan：Guardian 报道，<https://www.theguardian.com/football/live/2026/jun/29/brazil-v-japan-world-cup-2026-last-32-live>
- Germany 1-1 Paraguay, Paraguay advanced on penalties：Guardian 报道，<https://www.theguardian.com/football/live/2026/jun/29/germany-v-paraguay-world-cup-2026-last-32-live>
- Colombia 0-0 Portugal：Axios 报道，<https://www.axios.com/local/miami/2026/06/29/colombia-portugal-world-cup-miami-draw>
- Panama 0-2 England：英格兰对巴拿马结果来自已检索赛事结果摘要，待补更高质量单场来源。
- Algeria 3-3 Austria：SBNation 汇总，<https://www.sbnation.com/soccer/1120771/world-cup-schedule-scores-round-32>
