# 预测复盘统计 / Prediction Settlement Log

生成时间：2026-06-30  
口径：收益为正 = `SUCCESS`，收益为负 = `FAIL`，未核验赛果 = `PENDING`。  
注意：所有记录都是模拟下注复盘，不代表真实投注建议或收益承诺。

## 汇总

已核验 7 条预测，其中 6 条收益为正，1 条收益为负。

- 已核验总投入：70
- 已核验总回款：93.55
- 已核验净收益：+23.55
- 已核验成功率：85.71%
- 待核验：4 条

## 明细

| 比赛 | 策略 | 投入 | 赛果 | 回款 | 净收益 | 结论 |
|---|---|---:|---|---:|---:|---|
| 挪威 vs 法国 | 挪威胜+平+挪威+1平 | 100 | 待核验 |  |  | PENDING |
| 克罗地亚 vs 加纳 | 克罗地亚-1负+加纳胜+小额比分 | 10 | 待核验 |  |  | PENDING |
| 巴拿马 vs 英格兰 | 巴拿马+2胜+巴拿马+2平 | 10 | 巴拿马 0-2 英格兰 | 16.28 | +6.28 | SUCCESS |
| 哥伦比亚 vs 葡萄牙 | 哥伦比亚+1胜+哥伦比亚+1平 | 10 | 哥伦比亚 0-0 葡萄牙 | 12.29 | +2.29 | SUCCESS |
| 阿尔及利亚 vs 奥地利 | 阿尔及利亚胜+奥地利赢2球以上+总进球尾部 | 10 | 阿尔及利亚 3-3 奥地利 | 8.50 | -1.50 | FAIL |
| 约旦 vs 阿根廷 | 约旦+2胜+约旦+2平 | 10 | 待核验 |  |  | PENDING |
| 南非 vs 加拿大 | 南非+1胜+南非+1平 | 10 | 南非 0-1 加拿大 | 13.12 | +3.12 | SUCCESS |
| 巴西 vs 日本 | 巴西-1平+巴西-1负 | 10 | 巴西 2-1 日本 | 13.12 | +3.12 | SUCCESS |
| 巴西 vs 日本 更新 | 巴西-1平+巴西-1负 | 10 | 巴西 2-1 日本 | 13.17 | +3.17 | SUCCESS |
| 德国 vs 巴拉圭 | 德国-1平+德国-1负 | 10 | 德国 1-1 巴拉圭 | 17.07 | +7.07 | SUCCESS |
| 荷兰 vs 摩洛哥 | 平+摩洛哥胜 | 10 | 待赛/待核验 |  |  | PENDING |

## 复盘观察

1. 收益最好的结构来自“让球覆盖强队不大胜”，例如德国 -1 负、巴西 -1 平、南非 +1 平。
2. 亏损来自“主方向 + 高波动尾部”的混合结构，阿尔及利亚 vs 奥地利虽然命中总进球 6，但主仓没有命中，整体仍亏。
3. 精确比分和总进球尾部应继续作为极小仓位解释项，不宜作为主仓。
4. 待核验记录不计入成功率，等有可靠赛果后再追加结算。

## 已核验赛果来源

- Canada 1-0 South Africa：Guardian 报道，<https://www.theguardian.com/football/2026/jun/29/canada-south-africa-brazil-netherlands-world-cup>
- Brazil 2-1 Japan：Guardian 报道，<https://www.theguardian.com/football/live/2026/jun/29/brazil-v-japan-world-cup-2026-last-32-live>
- Germany 1-1 Paraguay, Paraguay advanced on penalties：Guardian 报道，<https://www.theguardian.com/football/live/2026/jun/29/germany-v-paraguay-world-cup-2026-last-32-live>
- Colombia 0-0 Portugal：Axios 报道，<https://www.axios.com/local/miami/2026/06/29/colombia-portugal-world-cup-miami-draw>
- Panama 0-2 England：英格兰对巴拿马结果来自已检索赛事结果摘要，待补更高质量单场来源。
- Algeria 3-3 Austria：SBNation 汇总，<https://www.sbnation.com/soccer/1120771/world-cup-schedule-scores-round-32>
