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

The current score clears the incumbent by about 0.2990% while retaining sub-1% practice drawdown. It uses 434 fewer filled trades than the momentum baseline.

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

The independent replay was written from the supplied ledger semantics and reproduces the complete official practice result, including the exact keep fraction, fees, fill quantities, and all six fills. For each slice below, both bot state and the 1 BTC ledger restart at the slice boundary; steps and fill numbers are therefore relative to that slice. The slices are contiguous and cover the practice window without overlap.

| Slice | Original steps | Score (pBTC) | Final (pBTC) | Worst drawdown | Trades | Fees (pBTC) | Rejected |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First half | 0-143 | 995,527,123,028 | 999,858,913,824 | 4,332 ppm | 1 | 1,201,380,885 | 0 |
| Second half | 144-287 | 1,020,417,363,845 | 1,029,325,665,275 | 8,654 ppm | 4 | 3,716,373,515 | 0 |
| First third | 0-95 | 1,000,000,000,000 | 1,000,000,000,000 | 0 ppm | 0 | 0 | 0 |
| Second third | 96-191 | 992,511,175,616 | 996,248,551,124 | 3,751 ppm | 2 | 1,190,517,205 | 0 |
| Final third | 192-287 | 1,020,417,363,845 | 1,029,325,665,275 | 8,654 ppm | 4 | 3,716,373,515 | 0 |

The quiet first third makes no entry and stays flat; it is not a loss collapse. The weaker first-half and middle-third slices lose less than 0.75% on the score metric, and no slice exceeds the full run's 8,654 ppm drawdown. Slice scores are diagnostic restarts, not additive components of the official full-window score.

Fallback and gap tests use synthetic 288-step inputs:

| Synthetic input | Filled orders | Rejections | Purpose |
| --- | --- | --- | --- |
| Gentle rising green candles | ETH and SOL buys at step 241 | 0 | Uptrend fallback from step 240 |
| Flat, then green from step 280 | ETH and SOL buys at step 281 | 0 | Green-candle-only fallback |
| Gentle input with ETH/SOL absent at step 241 | ETH and SOL buys at step 243 | 2 expected `no_candle` | Rejected-order cleanup and later eligibility; no `no_position` rejects |

The full practice run needs none of these fallback paths: its first RAY buy fills at step 119, setting `traded_ever` before the fallback opens at step 240.
