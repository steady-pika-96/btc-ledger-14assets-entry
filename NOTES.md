# Backtest Log

## Official practice-window verification

Driver: `process` (Docker is unavailable in the environment). The official harness verifies the kit and dataset, executes the bot twice, requires identical decisions, and independently reproduces the ledger score.

### Current strategy

- Score: **1,020,834,030,468 pBTC** (1.020834 BTC)
- Final BTC: **1,029,745,969,421 pBTC** (1.029746 BTC)
- Worst drawdown: **8,654 ppm** (0.8654%); keep fraction 1,023,978,571,542 / 1,032,917,962,516
- Filled trades: **6** (ETH 1, SOL 1, RAY 4)
- Rejected decisions: **0** of 864
- Fees, including mandatory closing sales: **4,920,925,113 pBTC**
- Determinism: both official executions produced action log SHA-256 `3006222ae5d555cfd06cfdf4e8a2002d7b0005c9e33e28ae0703d1c25b77d534`

Expected and observed fills match exactly: RAY buy step 119, RAY sell step 161, ETH and RAY buys step 231, RAY sell step 255, and SOL buy step 258. ETH and SOL are force-closed at the end and those closing sales are not counted as trades. The first buy fills before fallback step 240, so fallback cannot activate during this practice run.

### Comparators

| Entry | Score (pBTC) | Final (pBTC) | Worst drawdown | Trades | Fees (pBTC) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Current strategy | 1,020,834,030,468 | 1,029,745,969,421 | 8,654 ppm | 6 | 4,920,925,113 |
| Previously submitted incumbent | about 1,017,792,000,000 | 1,026,677,000,000 | about 0.87% | 9 | not supplied |
| Momentum baseline | 620,892,344,722 | 787,967,223,127 | about 21.2% | 440 | 232,407,921,365 |

The current score clears the incumbent by about 0.2995% while retaining sub-1% practice drawdown. It uses 434 fewer filled trades than the momentum baseline.

## Implementation checklist

- Momentum is `close * 10000 >= history[-17] * 10200`.
- Breakout is strictly `close * 10000 > previous_32_close_max * 10015` (0.15%, not 1.15%).
- Mean comparisons cross-multiply without rounding: `sum(last 8) * 4` versus `sum(last 32)`.
- Breadth requires two of ETH, SOL and RAY using each asset's latest history at that input line.
- Pending state is created only by an actual buy/sell response and is cleared on the asset's next line, whether filled or rejected by a timestamp gap.
- Buy entry price and peak begin at the fill candle's open; both buy and sell economics belong to the official next-open ledger.
- Cooldown starts at the sell fill timestamp and lasts eight 15-minute intervals.
- Stop and trailing exit comparisons are inclusive; the two-bar exit streak includes the fill candle.
- Fallback is limited to steps 240-286, only while no buy has ever filled, with normal warmup, cooldown and position-cap checks.

## Slice and synthetic-window checks

Results from the independent exact-integer replay will be recorded here after the final verification pass.
