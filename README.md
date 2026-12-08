# btc-ledger-14assets-entry

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/steady-pika-96/btc-ledger-14assets-entry/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/steady-pika-96/btc-ledger-14assets-entry/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

An entry for make.fun's [BTC Ledger: Trade 14 Assets, Keep the Most BTC](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) bounty. The single-file `main.py` bot uses Python 3.13's standard library only and trades ETH, SOL and RAY against BTC on 15-minute candles.

The strategy combines an 8/32-bar trend filter, 16-bar momentum, a 32-bar breakout, three-asset breadth, and green-candle confirmation. It holds at most two open or pending positions, buys 20% of total holdings, and exits 100% on a 1.2% initial stop, a 2.5% trailing stop, or two consecutive 8/32 downtrend bars. A tightly gated late-window fallback preserves trade eligibility when no buy has filled. See [STRATEGY.md](STRATEGY.md) for the exact integer conditions and fill semantics.

## Verified practice results

Official `grade-local` on the committed bot:

| Metric | Result |
| --- | ---: |
| Score | **1,020,834,030,468 pBTC** (1.020834 BTC) |
| Final BTC | 1,029,745,969,421 pBTC (1.029746 BTC) |
| Worst drawdown | 8,654 ppm (0.8654%) |
| Filled trades | 6 (ETH 1, SOL 1, RAY 4) |
| Rejected decisions | 0 of 864 |
| Fees, including closing sales | 4,920,925,113 pBTC |

The practice score exceeds the 1.017792 BTC incumbent and the 0.620892 BTC momentum baseline. Verification uses the process driver because Docker is unavailable. An independent exact-integer replay matches every official figure and fill; restarted half- and third-window slices have zero rejected decisions and no drawdown above 8,654 ppm. Synthetic windows confirm both fallback stages and missing-candle handling.

## Reproduce verification

```sh
node /path/to/kit/cli/makefun.mjs grade-local --kit /path/to/kit --bot /path/to/repo --driver process
```

The official command runs the committed bot twice and requires identical decisions. See [NOTES.md](NOTES.md) for the exact slice table, synthetic fallback checks, fill steps, fees, and comparator metrics.

## Run it

```sh
python3 main.py
```

The program reads one JSON candle per stdin line, writes and flushes exactly one JSON decision per line, and exits at EOF. It uses no network, environment secrets, external files, or third-party packages.
