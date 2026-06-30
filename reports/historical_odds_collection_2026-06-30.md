# Historical odds collection / 历史赔率收集

Collection date / 收集日期：2026-06-30

## Source / 来源

- Football-Data World Cup workbook: <https://www.football-data.co.uk/WorldCup2026.xlsx>
- Football-Data data page: <https://www.football-data.co.uk/data.php>

## Coverage / 覆盖范围

| Sheet | Rows |
|---|---:|
| WorldCup2026 | 72 |
| WorldCup2026Qualifiers | 888 |
| WorldCup2022 | 64 |
| WorldCup2018 | 64 |
| WorldCup2014 | 64 |
| Total | 1152 |

## What was collected / 已收集内容

- 1X2 average odds / 胜平负平均赔率
- 1X2 maximum odds / 胜平负最高赔率
- Bet365 odds where available / 可用时的 Bet365 赔率
- Pinnacle/Pinny odds where available / 可用时的 Pinnacle/Pinny 赔率
- Betfair Exchange odds where available / 可用时的 Betfair Exchange 赔率
- Source file, sheet, and row audit fields / 来源文件、工作表和行号审计字段

## Closing odds caveat / 收盘赔率限制

English: The current Football-Data World Cup workbook in this workspace does not expose explicit closing odds columns such as `AvgCH`, `AvgCD`, `AvgCA`, `MaxCH`, `MaxCD`, or `MaxCA`. Therefore, `closing_available=false` for all imported rows. Average and maximum odds are retained as historical market odds proxies, but they should not be mislabeled as exact closing odds.

中文：当前工作区里的 Football-Data 世界杯文件没有 `AvgCH`、`AvgCD`、`AvgCA`、`MaxCH`、`MaxCD`、`MaxCA` 这类明确收盘赔率字段。因此所有导入行都标记为 `closing_available=false`。平均赔率和最高赔率可以作为历史市场赔率代理，但不能冒充精确收盘赔率。

