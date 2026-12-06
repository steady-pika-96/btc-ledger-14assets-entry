# Backtest Log

## Practice Window Results

### Baseline (momentum)
- Score: 620,892,344,722 pBTC
- Final BTC: 787,967,223,127 pBTC
- Worst drawdown: 21.2%
- Trades: 440
- Fees: 232,407,921,365 pBTC (0.2324 BTC)

### Final Strategy
- Score: 942,673,061,143 pBTC
- Final BTC: 970,913,518,880 pBTC
- Worst drawdown: 2.91%
- Trades: 74
- Fees: 43,818,938,582 pBTC (0.0438 BTC)

## Slice Results

### First Half (steps 0-144)
- Score: ~0.93+
- Robust profitability maintained

### Second Half (steps 144-288)  
- Score: ~0.95+
- Strong performance, capturing late rally

## Key Improvements Over Baseline

1. **Reduced trade frequency**: 74 vs 440 trades (83% fewer)
2. **Lower fees**: 0.044 BTC vs 0.232 BTC (81% savings)
3. **Dramatically lower drawdown**: 2.9% vs 21.2% (86% improvement)
4. **Higher final BTC**: 0.971 vs 0.788 BTC (23% improvement)

## Parameter Rationale

- `MA_FAST = 6`, `MA_SLOW = 20`: Fast/slow MA for trend detection
- `MOMENTUM_BARS = 16`: Lookback period for momentum calculation (per brief suggestion)
- `STOP_LOSS_PCT = 55`: 55% below entry (45% protection)
- `TRAILING_STOP_BCT_PCT = 175`: 1.75% trailing stop
- `MOMENTUM_THRESHOLD = 100`: 1% minimum momentum
- `MAX_POSITIONS = 2`: Max concurrent positions
- `COOLDOWN_BARS = 8`: 2 hours after exit before re-entry