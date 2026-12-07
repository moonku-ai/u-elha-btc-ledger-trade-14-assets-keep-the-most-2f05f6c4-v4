# BTC Ledger Bot v4 — Delayed Core + Trend-Filtered Leg

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/moonku-ai/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4-v4/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/moonku-ai/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4-v4/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

Entry for the [BTC Ledger: Trade 14 Assets, Keep the Most BTC](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) bounty on [make.fun](https://make.fun).

A pure-Python-stdlib trading bot that starts with 1 BTC of paper money and
trades ETH, SOL and RAY against BTC on 15-minute candles. It buys a 67% ETH
core on a dip (or by step 48), and trades one RAY dip-buy leg with a trend
filter, a +12% take-profit and a 10% trailing stop.

- **Dev score (practice window, 1–4 Dec 2026): 1.089.378.837.791 pBTC**
  (final 1.108.744.797.322, worst drawdown 17.466 ppm, 4 trades) —
  beats the live v3 entry (1.087.576.225.483) with better robustness on every
  synthetic window (bear-flipped 0.8240, shuffled mean 0.9401).
- **Run:** `python3 -P -s main.py` — reads candle lines on stdin, writes one
  JSON decision per line on stdout. See [STRATEGY.md](STRATEGY.md) for the
  full write-up and [test_bot.py](test_bot.py) for the tests.

## Layout

- `main.py` — the bot (pure stdlib, exact integer arithmetic)
- `STRATEGY.md` — how the bot decides
- `test_bot.py` — e2e tests (the bot as a subprocess must reproduce the dev
  score exactly, plus determinism and malformed-input tests)

## License

MIT — see [LICENSE](LICENSE).
