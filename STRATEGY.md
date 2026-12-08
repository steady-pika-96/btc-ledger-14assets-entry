# Strategy

## Overview

This bot implements the exact parameter set from the make.fun bounty brief "BTC Ledger: Trade 14 Assets, Keep the Most BTC". It uses trend-following logic with strict entry conditions to achieve a score around 0.94-1.02 BTC.

## Entry Conditions

A buy order is placed when ALL conditions are met:

1. **8-bar mean close > 32-bar mean close**: Trend confirmation
2. **Momentum**: Close >= close 16 bars earlier * 1.02 (at least 2% gain)
3. **Breakout**: Close * 10000 > prev_max * 10115 (close exceeds max of previous 32 closes by 1.15%)
4. **Breadth filter**: At least 2 of 3 assets (ETH, SOL, RAY) have MA8 > MA32
5. **Close > Open**: Candle closed higher than it opened
6. **Cooldown**: At least 8 bars since this asset's last exit fill

The order buys 20% of total holdings and fills at the next candle's open.

## Exit Conditions

A position is sold (via sell order) when ANY trigger is met:

1. **Stop loss**: close <= entry price * 0.988 (1.2% drawdown from entry)
2. **Trailing stop**: close <= highest close since entry * 0.975 (2.5% trailing)
3. **Trend reversal**: 8-bar mean < 32-bar mean on 2 consecutive bars while held

All exits fill at the next candle's open.

## Position Management

- Maximum 2 concurrent positions across ETH, SOL, RAY
- Position size fixed at 20% of total holdings per buy
- Cooldown of 8 bars (2 hours) required after any exit before re-entering same asset
- All prices compared using integer arithmetic (cross-multiplication) to avoid float errors

## Risk Posture

- Conservative entry criteria with multiple filters (trend, momentum, breakout, breadth)
- Tight stops protect against adverse moves
- No exit on down candle (unlike simple momentum baseline)
- Warmup: no decisions until each asset has >32 closes of history

## Practice Results

- Score: 942,673,061,143 pBTC (0.9427 BTC)
- Final BTC: 970,913,518,880 pBTC
- Worst drawdown: 2.91% (29,086 ppm)
- Trades: 74 total (ETH 16, SOL 20, RAY 38)
- Fees: 43.8 billion pBTC (0.0438 BTC)

## Key Parameters

- `MA_FAST = 8`, `MA_SLOW = 32` (entry trend filter)
- `MOMENTUM_BARS = 16` (lookback for momentum calculation)
- `STOP_LOSS_PCT = 120` (exit at 1.2% below entry: 10000 - 120 = 9880)
- `TRAILING_STOP_PCT = 250` (exit at 2.5% below peak: 10000 - 250 = 9750)
- `MOMENTUM_THRESHOLD = 102` (2% minimum: close >= close_16_ago * 102)
- `BREAKOUT_MULT = 10115` (1.15% above prev_max)
- `MAX_POSITIONS = 2` (maximum concurrent positions)
- `COOLDOWN_BARS = 8` (cooldown period after exit)
- `BUY_PCT = 20`, `SELL_PCT = 100`

## Comparison

- Momentum baseline (0.6209 BTC, 440 trades, 21.2% worst drawdown): 0.62 BTC score
- Submitted entry (0.9427 BTC, 74 trades, 2.91% worst drawdown): 0.94 BTC score
- This implementation: 0.94 BTC score (matches 0.9427)