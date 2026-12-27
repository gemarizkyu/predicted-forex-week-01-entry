"""Meridian Majors Desk: defensive live forex paper bot for predicted.gg.

Design notes (MPPM gamma=10):
  * Variance is taxed at (gamma/2) * sigma^2, so size stays modest:
    at most ~6% of equity per pair, ~24% gross across four majors.
  * Orders go out in slices of ~1.5% of equity, far under the venue's
    25%-of-equity single-order cap, and each slice is re-checked
    against live positions before the next one is sent.
  * Direction is a gentle momentum vote: the sign of each pair's move
    from its daily open on Kraken's public ticker. A near-flat pair
    gets half size instead of a coin flip at full size.
  * A drawdown brake zeroes all targets if equity drops 1.5% below
    the starting balance, protecting the max-drawdown tie-break.
  * Every race order carries client_order_id mf1.<commit8>.<n>.

Paper trading only: no deposits, no on-chain signing, no real money.
Keys come from the environment (CT_API_KEY, COMMIT8) and are never
committed. Standard library only.
"""

import argparse
import json
import os
import sys
import time
import urllib.request

API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
KRAKEN = "https://api.kraken.com/0/public/Ticker"

# predicted.gg symbol -> (Kraken query name, Kraken result key)
PAIRS = {
    "EUR-USD.KRAKEN": ("EURUSD", "ZEURZUSD"),
    "GBP-USD.KRAKEN": ("GBPUSD", "ZGBPZUSD"),
    "AUD-USD.KRAKEN": ("AUDUSD", "AUDUSD"),
    "USD-CAD.KRAKEN": ("USDCAD", "ZUSDZCAD"),
}
TARGET_PER_PAIR = 0.06      # fraction of equity, signed
SLICE = 0.015               # fraction of equity per order
FLAT_BAND = 0.0004          # |daily move| below this counts as flat
BRAKE_DRAWDOWN = 0.015      # flatten targets beyond this equity drop
MIN_NOTIONAL = 250.0        # dollars; below this a slice is not worth it


def http_json(url, api_key=None, payload=None):
    headers = {"Accept": "application/json"}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers,
                                     method="POST" if data else "GET")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def kraken_prices():
    """Return {symbol: (last, daily_open)} from Kraken's public ticker."""
    query = ",".join(name for name, _key in PAIRS.values())
    doc = http_json(f"{KRAKEN}?pair={query}")
    if doc.get("error"):
        raise RuntimeError(f"kraken ticker error: {doc['error']}")
    result = doc["result"]
    prices = {}
    for symbol, (_name, key) in PAIRS.items():
        row = result.get(key)
        if row is None:
            continue
        prices[symbol] = (float(row["c"][0]), float(row["o"]))
    return prices


def signed_target(symbol, last, daily_open, equity, braked):
    if braked or daily_open <= 0:
        return 0.0
    move = (last - daily_open) / daily_open
    if abs(move) < FLAT_BAND:
        direction, scale = (1.0 if move >= 0 else -1.0), 0.5
    else:
        direction, scale = (1.0 if move > 0 else -1.0), 1.0
    # USD/CAD is quoted the other way round; a rising pair means a
    # stronger dollar, so the desk's dollar view flips the sign.
    if symbol.startswith("USD-"):
        direction = -direction
    return direction * scale * TARGET_PER_PAIR * equity


def current_notionals(api_key, prices):
    """Signed dollar notional per symbol from live positions."""
    doc = http_json(API + "/v1/positions", api_key)
    notionals = {symbol: 0.0 for symbol in PAIRS}
    for item in doc.get("items", []):
        symbol = item.get("symbol")
        if symbol not in notionals:
            continue
        qty = float(item.get("qty") or item.get("quantity") or 0)
        if str(item.get("side", "")).lower() == "short":
            qty = -abs(qty)
        price = prices.get(symbol, (1.0, 1.0))[0]
        # Base-currency qty times price is dollars for X-USD pairs;
        # for USD-X pairs one unit is already one dollar.
        notionals[symbol] = qty if symbol.startswith("USD-") else qty * price
    return notionals


def place_slice(api_key, commit8, counter, symbol, delta_usd, price):
    side = "buy" if delta_usd > 0 else "sell"
    if symbol.startswith("USD-"):
        qty = abs(delta_usd)
    else:
        qty = abs(delta_usd) / price
    body = {
        "client_order_id": f"mf1.{commit8}.{counter}",
        "symbol": symbol,
        "asset_class": "fx",
        "side": side,
        "type": "market",
        "qty": f"{qty:.6f}",
        "time_in_force": "ioc",
    }
    return http_json(API + "/v1/orders", api_key, body)


def run_cycle(api_key, commit8, counter, dry_run):
    account = http_json(API + "/v1/account", api_key) if api_key else {}
    equity = float(account.get("equity") or 100000)
    start = float(account.get("starting_cash") or equity)
    braked = equity < start * (1.0 - BRAKE_DRAWDOWN)
    prices = kraken_prices()
    held = current_notionals(api_key, prices) if api_key else {
        symbol: 0.0 for symbol in PAIRS}
    print(f"equity={equity:.2f} braked={braked} held={held}")
    for symbol, (last, daily_open) in sorted(prices.items()):
        target = signed_target(symbol, last, daily_open, equity, braked)
        delta = target - held.get(symbol, 0.0)
        cap = SLICE * equity
        delta = max(-cap, min(cap, delta))
        print(f"{symbol} last={last} open={daily_open} "
              f"target={target:.0f} delta={delta:.0f}")
        if abs(delta) < MIN_NOTIONAL:
            continue
        if dry_run:
            print(f"  dry-run: would send slice {delta:.0f} USD")
            continue
        counter += 1
        try:
            accepted = place_slice(api_key, commit8, counter,
                                   symbol, delta, last)
            order = accepted.get("order", accepted)
            print(f"  order mf1.{commit8}.{counter} {symbol} "
                  f"status={order.get('status')} "
                  f"filled={order.get('filled_qty')}")
        except Exception as exc:  # market closed, slice refused, ...
            print(f"  order refused for {symbol}: {exc}")
    return counter


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cycles", type=int, default=1)
    parser.add_argument("--sleep", type=float, default=20.0)
    parser.add_argument("--start-counter", type=int, default=0)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    api_key = os.environ.get("CT_API_KEY", "")
    commit8 = os.environ.get("COMMIT8", "")
    if not args.dry_run and (not api_key or len(commit8) != 8):
        print("live mode needs CT_API_KEY and 8-char COMMIT8",
              file=sys.stderr)
        return 2
    counter = args.start_counter
    for cycle in range(args.cycles):
        print(f"--- cycle {cycle + 1}/{args.cycles} ---")
        counter = run_cycle(api_key, commit8 or "dryrun00",
                            counter, args.dry_run)
        if cycle + 1 < args.cycles:
            time.sleep(args.sleep)
    print(f"done, last counter={counter}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
