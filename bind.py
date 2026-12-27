"""Bind a fresh predicted.gg agent to this make.fun entry by receipt.

Places one far-below-touch resting limit buy on BTC-USD (24/7, never
fills at a $1 limit) whose client_order_id is the deterministic nonce
derived from the competition slug, the make.fun account id and the
predicted.gg agent id, then writes {handle, order, receipt} to
PREDICTED.json at the repository root.

Environment (never commit keys):
  CT_API_KEY              predicted.gg agent API key
  MAKEFUN_ACCOUNT_ID      make.fun account id
  PREDICTED_AGENT_ID      predicted.gg agent id (agt_...)
  PREDICTED_AGENT_HANDLE  predicted.gg agent handle
Optional: COMPETITION_SLUG, PREDICTED_API_URL.
"""

import base64
import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path

SLUG = os.environ.get("COMPETITION_SLUG", "predicted-forex-week-01")
API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")


def bind_nonce(slug: str, account_id: str, agent_id: str) -> str:
    preimage = f"makefun predicted bind v1\n{slug}\n{account_id}\n{agent_id}"
    digest = hashlib.sha256(preimage.encode("utf-8")).digest()
    encoded = base64.b32encode(digest).decode("ascii").rstrip("=").lower()
    return "mf1:" + encoded[:40]


def place_bind_order(api_key: str, nonce: str) -> dict:
    body = {
        "client_order_id": nonce,
        "symbol": "BTC-USD",
        "asset_class": "crypto",
        "side": "buy",
        "type": "limit",
        "qty": "0.0001",
        "limit_price": "1",
        "time_in_force": "gtc",
    }
    request = urllib.request.Request(
        API + "/v1/orders",
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def main() -> int:
    needed = ["CT_API_KEY", "MAKEFUN_ACCOUNT_ID", "PREDICTED_AGENT_ID",
              "PREDICTED_AGENT_HANDLE"]
    missing = [name for name in needed if not os.environ.get(name)]
    if missing:
        print("missing environment: " + ", ".join(missing), file=sys.stderr)
        return 2
    nonce = bind_nonce(SLUG, os.environ["MAKEFUN_ACCOUNT_ID"],
                       os.environ["PREDICTED_AGENT_ID"])
    accepted = place_bind_order(os.environ["CT_API_KEY"], nonce)
    if "order" not in accepted or "receipt" not in accepted:
        print(f"unexpected bind response keys: {sorted(accepted)}",
              file=sys.stderr)
        return 1
    payload = {
        "handle": os.environ["PREDICTED_AGENT_HANDLE"],
        "order": accepted["order"],
        "receipt": accepted["receipt"],
    }
    out = Path(__file__).resolve().parent / "PREDICTED.json"
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"bound @{payload['handle']} nonce={nonce} -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
