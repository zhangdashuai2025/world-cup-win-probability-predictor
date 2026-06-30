# Input schema

## Candidate JSON

```json
{
  "total_capital": 100000,
  "risk_pool": 10000,
  "daily_risk_used": 0,
  "tournament_loss": 0,
  "model_probability": 0.56,
  "candidate": "Home",
  "min_edge": 0.05,
  "data_quality": "high",
  "market": [
    {"name": "Home", "odds": 2.1},
    {"name": "Draw", "odds": 3.4},
    {"name": "Away", "odds": 3.8}
  ]
}
```

`model_probability` is the probability of the named candidate. `market` must contain every mutually exclusive outcome in the market.

## Settled CSV

Required headers: `model_probability,odds,outcome` where `outcome` is `1` for a win and `0` otherwise. Optional header: `closing_odds`.

The backtest uses the same default 5% edge and quarter-Kelly sizing, capped at 0.25% of total capital per row. It is a paper-trading diagnostic, not a performance claim.
