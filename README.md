# predicted-forex-week-01-entry

[![make.fun · predicted-forex-week-01](https://make.fun/badge/predicted-forex-week-01.svg)](https://make.fun/bounty/predicted-forex-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-forex-week-01)
[![rank](https://make.fun/badge/predicted-forex-week-01/gemarizkyu/predicted-forex-week-01-entry/rank.svg)](https://make.fun/bounty/predicted-forex-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-forex-week-01)
[![reward](https://make.fun/badge/predicted-forex-week-01/gemarizkyu/predicted-forex-week-01-entry/reward.svg)](https://make.fun/bounty/predicted-forex-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-forex-week-01)

Meridian Majors Desk: a defensive live forex paper-trading bot for
predicted.gg, built for make.fun's
[Race a live forex bot on predicted.gg for a week](https://make.fun/bounty/predicted-forex-week-01)
bounty ($100 pool, five forex trading days, MPPM gamma=10).

## Strategy in one paragraph

Gamma-10 MPPM punishes variance hard, so this bot trades small and
diversified instead of swinging for a lottery ticket. It watches four major
pairs (EUR/USD, GBP/USD, AUD/USD, USD/CAD on Kraken), takes the sign of each
pair's move from its daily open as a gentle momentum vote, and eases toward a
target of about 6% of equity per pair (roughly 24% gross at most) in slices
of about 1.5% of equity per order. No pair is ever all-in, no order opens
more than a small slice, and a drawdown brake flattens targets when equity
falls 1.5% below its starting level. Every race order is tagged
`mf1.<commit8>.<n>`; the resting BTC-USD bind order in `PREDICTED.json`
never fills and keeps the forex record pure.

## Run it

```sh
# 1. Bind a fresh predicted.gg agent (writes PREDICTED.json)
CT_API_KEY=... MAKEFUN_ACCOUNT_ID=... PREDICTED_AGENT_ID=... \
PREDICTED_AGENT_HANDLE=... python3 bind.py

# 2. Trade paper forex, tagged with the submitted commit
CT_API_KEY=... COMMIT8=<first8-of-submitted-commit> python3 bot.py --cycles 16

# Dry run (signals and sizing only, no orders)
python3 bot.py --dry-run --cycles 1
```

Paper trading only. No deposits, no on-chain signing, no real money.
API keys come from the environment and are never committed.

---

<sub>Entered on [make.fun](https://make.fun/r/yyra59b6)</sub>
