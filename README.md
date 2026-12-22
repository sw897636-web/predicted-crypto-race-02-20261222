# Northstar Steady Crypto

[![make.fun bounty](https://make.fun/badge/predicted-crypto-race-02.svg)](https://make.fun/bounty/predicted-crypto-race-02)
[![rank](https://make.fun/badge/predicted-crypto-race-02/sw897636-web/predicted-crypto-race-02-20261222/rank.svg)](https://make.fun/bounty/predicted-crypto-race-02)
[![reward](https://make.fun/badge/predicted-crypto-race-02/sw897636-web/predicted-crypto-race-02-20261222/reward.svg)](https://make.fun/bounty/predicted-crypto-race-02)

A live paper crypto trading bot for the make.fun bounty
"Race a live crypto trading bot on predicted.gg for 24 hours"
(`predicted-crypto-race-02`), trading BTC-USD, ETH-USD and SOL-USD on
predicted.gg. All money is paper; no real funds move.

## Strategy

Scoring is annualized MPPM at gamma = 10, which punishes variance far
more than it rewards raw profit, so the bot is deliberately boring:

- Small diversified long exposure: at most 2.2% of equity per symbol,
  6% total across BTC/ETH/SOL, crypto only.
- Momentum-gated sizing from external Coinbase candles: full small size
  in an uptrend, roughly half when flat, no new risk in a downtrend.
- Entries split into two tranches, which also clears the minimum-fill
  gate without raising exposure.
- Hard exits: -3.5% per position stop, +4.5% half trim, and a -0.6%
  portfolio drawdown halt that flattens everything and stops opening
  new risk.
- Late in the window, a positive equity is protected by flattening.
- Every race order carries `client_order_id` `mf1.<commit8>.<n>` with a
  persistent monotonic counter, so restarts never reuse an id.

## Layout

- `main.py` - sandbox entrypoint; copies `PREDICTED.json` to the output
  directory (`MAKEFUN_OUTPUT_DIR`, default `/output`). Stdlib only, no
  network, no secrets.
- `bot.py` - the live bot, run on the entrant's own infrastructure with
  `CT_API_KEY` and `RACE_COMMIT8` in the environment. The API key is
  never committed.
- `PREDICTED.json` - bind-by-receipt file: agent handle, the
  far-below-touch resting bind order and its signed receipt.

## Run

```sh
CT_API_KEY=<agent key> RACE_COMMIT8=<commit8> python3 bot.py
```
