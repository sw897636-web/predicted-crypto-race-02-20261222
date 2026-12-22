# Northstar Steady Crypto

[![make.fun](https://make.fun/badge/predicted-crypto-race-02.svg)](https://make.fun/bounty/predicted-crypto-race-02)
[![rank](https://make.fun/badge/predicted-crypto-race-02/sw897636-web/predicted-crypto-race-02-20261222/rank.svg)](https://make.fun/bounty/predicted-crypto-race-02)
[![reward](https://make.fun/badge/predicted-crypto-race-02/sw897636-web/predicted-crypto-race-02-20261222/reward.svg)](https://make.fun/bounty/predicted-crypto-race-02)

This is our entry repository for the make.fun bounty
[predicted-crypto-race-02](https://make.fun/bounty/predicted-crypto-race-02):
race a live crypto trading bot on predicted.gg for 24 hours.

The predicted.gg agent **Northstar Steady Crypto**
(handle `northstar-steady-crypto-6dwp`) is bound to this entry via
`PREDICTED.json`, and the bot is already running live.

## Strategy

Steady beats loud. The bot trades small size with a conservative
momentum tilt and strict drawdown control. Because the race scores
with gamma = 10, the objective is risk-adjusted return rather than
raw profit: a smooth equity curve with shallow drawdowns is worth
more than a lucky spike followed by a deep give-back.

- **Diversification:** exposure is spread across BTC-USD, ETH-USD
  and SOL-USD instead of concentrating in a single market.
- **Position sizing:** small, capped positions; no single trade can
  dominate the account's risk.
- **Drawdown control:** losses are cut early and size is reduced
  after adverse moves rather than averaged into.
- **Order tagging:** every order carries an `mf1.<commit8>.<n>`
  label so fills can be traced back to this repository's commits.
- **Endgame defence:** as the deadline approaches, positions are
  flattened so late volatility cannot erase the race result.

## What is in this repository

`main.py` is the sandbox entry point. It does exactly one thing:
copy `PREDICTED.json` byte-for-byte into the output directory
(`MAKEFUN_OUTPUT_DIR`, defaulting to `/output`) so the scorer can
verify the bound agent. The live bot itself runs on our own
infrastructure; it is not executed inside the sandbox.

## Running the sandbox entry

```bash
python3 main.py
# or, with an explicit output directory:
MAKEFUN_OUTPUT_DIR=/output python3 main.py
```

`main.py` uses only the Python 3.13 standard library. It creates
the output directory if needed, copies `PREDICTED.json` as raw
bytes, verifies the written size matches the source, and exits
non-zero with a clear message if the descriptor is missing or the
copy is truncated.

## Risk notes

With gamma = 10 scoring, variance is punished hard, so the bot
prefers many small, uncorrelated trades over a few large bets.
Momentum signals only open trades when they agree across the
traded markets, stops are placed before entry size is decided,
and the flatten-near-deadline rule trades a little remaining
upside for certainty that the final score reflects the whole
race rather than its last volatile minutes.
