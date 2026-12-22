"""Northstar Steady Crypto: a small, patient paper-trading bot.

Strategy summary (gamma = 10, deliberately conservative):
  * Watch BTC, ETH and SOL spot prices on Coinbase.
  * Measure roughly one hour of momentum for each coin.
  * Buy a tiny slice (about 0.4% of equity) when momentum turns
    positive and we hold nothing in that coin.
  * Sell the whole position when momentum turns negative.
  * Stop opening new positions after a 1.5% drawdown from the
    equity peak, and flatten everything near the race deadline.

Only the Python standard library is used, so the bot runs anywhere
python3 does.  Configuration arrives through environment variables;
no secret is ever written to disk or to the log.
"""

import json
import os
import signal
import sys
import time
import urllib.error
import urllib.request
from collections import deque
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
API_KEY = os.environ.get("CT_API_KEY", "")
AGENT_HANDLE = os.environ.get("PREDICTED_AGENT_HANDLE", "")
RACE_COMMIT8 = os.environ.get("RACE_COMMIT8", "unknown0")[:8]
API_URL = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
STATE_PATH = os.environ.get("BOT_STATE", os.path.join(HERE, "bot-state.json"))
LOG_PATH = os.environ.get("BOT_LOG", os.path.join(HERE, "bot.log"))

SYMBOLS = ["BTC-USD", "ETH-USD", "SOL-USD"]
TICK_SECONDS = 240
MOMENTUM_WINDOW = 3600
ORDER_FRACTION = 0.004
DRAWDOWN_LIMIT = 0.015
FLATTEN_AT = datetime(2026, 12, 22, 20, 30, tzinfo=timezone.utc)

_running = True


def _handle_sigterm(signum, frame):
    global _running
    _running = False
    log("received SIGTERM, will exit after this tick")


def log(message):
    stamp = datetime.now(timezone.utc).isoformat()
    line = f"{stamp} {message}"
    print(line, flush=True)
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError as exc:
        print(f"{stamp} log write failed: {exc}", file=sys.stderr, flush=True)


def load_state():
    state = {
        "seq": 0,
        "orders": 0,
        "peak_equity": None,
        "start_equity": None,
        "halted": False,
    }
    try:
        with open(STATE_PATH, encoding="utf-8") as handle:
            saved = json.load(handle)
        if isinstance(saved, dict):
            state.update(saved)
    except (OSError, ValueError):
        log("no readable state file, starting fresh")
    return state


def save_state(state):
    tmp_path = STATE_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as handle:
        json.dump(state, handle, indent=2, sort_keys=True)
        handle.write("\n")
    os.replace(tmp_path, STATE_PATH)


def api_request(method, path, payload=None):
    """Call the predicted.gg API with bearer auth and two retries."""
    body = None
    headers = {"Accept": "application/json", "User-Agent": "Mozilla/5.0"}
    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    last_error = None
    for attempt in range(3):
        request = urllib.request.Request(
            API_URL + path, data=body, headers=headers, method=method
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read().decode("utf-8")
            return json.loads(raw) if raw.strip() else {}
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            last_error = exc
            log(f"api {method} {path} attempt {attempt + 1} failed: {exc}")
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"api {method} {path} failed after retries: {last_error}")


def read_equity():
    account = api_request("GET", "/v1/account")
    if isinstance(account, dict):
        nested = account.get("account") or account.get("data") or account
        if isinstance(nested, dict):
            for field in ("equity", "total_equity", "balance"):
                value = nested.get(field)
                if value is not None:
                    return float(value)
    raise RuntimeError(f"no equity field in account response: {account!r}")


def read_positions():
    """Return {symbol: qty} for open positions, tolerating field names."""
    raw = api_request("GET", "/v1/positions")
    rows = raw
    if isinstance(raw, dict):
        rows = raw.get("positions") or raw.get("data") or []
    positions = {}
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        symbol = row.get("symbol") or row.get("asset") or ""
        qty = row.get("qty", row.get("quantity", row.get("amount", 0)))
        try:
            qty = float(qty)
        except (TypeError, ValueError):
            continue
        if symbol and qty != 0:
            positions[str(symbol)] = qty
    return positions


_price_cache = {}


def fetch_price(symbol):
    """Spot price with short retries; fall back to a recent cached value.

    A single flaky price request should not blind the bot for a whole
    tick, but a stale price must never drive a trade for long, so the
    cache is only trusted for ten minutes.
    """
    url = f"https://api.coinbase.com/v2/prices/{symbol}/spot"
    last_error = None
    for attempt in range(3):
        request = urllib.request.Request(
            url, headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"}
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.loads(response.read().decode("utf-8"))
            price = float(payload["data"]["amount"])
            _price_cache[symbol] = (time.time(), price)
            return price
        except Exception as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))
    cached = _price_cache.get(symbol)
    if cached and time.time() - cached[0] < 600:
        log(f"using cached price for {symbol} after fetch failure: {last_error}")
        return cached[1]
    raise RuntimeError(f"price fetch failed for {symbol}: {last_error}")


def momentum(history, now, price):
    """Price change versus the sample closest to one hour ago."""
    target = now - MOMENTUM_WINDOW
    best = None
    for stamp, old_price in history:
        if best is None or abs(stamp - target) < abs(best[0] - target):
            best = (stamp, old_price)
    if best is None or now - best[0] < MOMENTUM_WINDOW // 2:
        return 0.0
    return price / best[1] - 1.0


def format_qty(qty):
    text = f"{qty:.8f}".rstrip("0").rstrip(".")
    return text if text else "0"


def place_order(state, symbol, side, qty):
    state["seq"] = int(state.get("seq", 0)) + 1
    client_order_id = f"mf1.{RACE_COMMIT8}.{state['seq']}"
    save_state(state)
    payload = {
        "symbol": symbol,
        "asset_class": "crypto",
        "side": side,
        "type": "market",
        "qty": format_qty(qty),
        "time_in_force": "gtc",
        "client_order_id": client_order_id,
    }
    result = api_request("POST", "/v1/orders", payload)
    state["orders"] = int(state.get("orders", 0)) + 1
    save_state(state)
    log(f"order {client_order_id} {side} {payload['qty']} {symbol} -> {result!r}")
    return result


def tick(state, histories):
    equity = read_equity()
    if state.get("start_equity") is None:
        state["start_equity"] = equity
    peak = state.get("peak_equity")
    state["peak_equity"] = equity if peak is None else max(float(peak), equity)
    if equity < state["peak_equity"] * (1.0 - DRAWDOWN_LIMIT):
        if not state.get("halted"):
            log(f"drawdown guard tripped at equity={equity:.2f}")
        state["halted"] = True
    positions = read_positions()
    flattening = datetime.now(timezone.utc) >= FLATTEN_AT
    now = time.time()
    for symbol in SYMBOLS:
        try:
            price = fetch_price(symbol)
        except Exception as exc:
            log(f"price fetch failed for {symbol}: {exc}")
            continue
        history = histories[symbol]
        move = momentum(history, now, price)
        history.append((now, price))
        held = positions.get(symbol, 0.0)
        log(f"{symbol} price={price:.2f} momentum={move:+.4%} held={held}")
        if flattening:
            if held > 0:
                place_order(state, symbol, "sell", held)
            continue
        if held > 0 and move < 0:
            place_order(state, symbol, "sell", held)
        elif held == 0 and move > 0 and not state.get("halted"):
            qty = equity * ORDER_FRACTION / price
            if qty > 0:
                place_order(state, symbol, "buy", qty)
    save_state(state)
    log(
        f"tick equity={equity:.2f} peak={state['peak_equity']:.2f} "
        f"halted={bool(state.get('halted'))} orders={state.get('orders', 0)}"
    )


def main():
    signal.signal(signal.SIGTERM, _handle_sigterm)
    signal.signal(signal.SIGINT, _handle_sigterm)
    state = load_state()
    histories = {symbol: deque(maxlen=64) for symbol in SYMBOLS}
    log(
        f"bot starting handle={AGENT_HANDLE or '-'} commit={RACE_COMMIT8} "
        f"seq={state.get('seq', 0)} orders={state.get('orders', 0)}"
    )
    while _running:
        try:
            tick(state, histories)
        except Exception as exc:
            log(f"tick failed, continuing: {exc!r}")
            try:
                save_state(state)
            except OSError as save_exc:
                log(f"state save failed: {save_exc}")
        slept = 0
        while _running and slept < TICK_SECONDS:
            time.sleep(1)
            slept += 1
    log("bot stopped cleanly")
    return 0


if __name__ == "__main__":
    sys.exit(main())
