"""
Copy-trade a Polymarket account: poll their trades and place matching orders.

- Fetches trades from Polymarket Data API for a target wallet.
- For each new trade: places the same side/price/size (scaled) via CLOB using your .env credentials.

Requirements:
  - .env: POLY_PRIVATE_KEY, (optional) POLY_FUNDER, POLY_SIGNATURE_TYPE, POLY_CHAIN_ID
  - pip install -r requirements.txt

Environment:
  COPY_TARGET_WALLET   = Polymarket profile address (0x...) to copy. Required.
  COPY_POLL_SEC        = Seconds between polls (default 10). Min 1 (lowest delay; API allows 200 req/10s).
  COPY_SIZE_MULTIPLIER = Multiply copied size by this (default 1.0). Use 0.5 for half size.
  COPY_MIN_SIZE        = Minimum size to place (default 1.0). Trades below this are skipped.
  COPY_MAX_SIZE        = Cap size per order (default 100.0). Trades above are capped.
  COPY_DRY_RUN         = 1 to only log trades, do not place orders.

Run:
  python copy_trade.py
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
from pathlib import Path

import aiohttp

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

if load_dotenv is not None:
    load_dotenv(Path(__file__).resolve().parent / ".env")

from execution import place_order

DATA_API_BASE = "https://data-api.polymarket.com"
TRADES_URL = f"{DATA_API_BASE}/trades"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def _trade_key(t: dict) -> str:
    """Unique key for a trade to avoid duplicate copies."""
    tx = t.get("transactionHash") or ""
    ts = t.get("timestamp") or 0
    asset = t.get("asset") or ""
    side = t.get("side") or ""
    price = t.get("price")
    size = t.get("size")
    return f"{tx}|{ts}|{asset}|{side}|{price}|{size}"


async def fetch_trades_for_user(session: aiohttp.ClientSession, user: str) -> list[dict]:
    """GET /trades?user=... from Polymarket Data API."""
    params = {"user": user, "limit": 100}
    try:
        async with session.get(TRADES_URL, params=params, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            if resp.status != 200:
                logger.warning("Data API returned %s: %s", resp.status, await resp.text())
                return []
            return await resp.json()
    except asyncio.TimeoutError:
        logger.warning("Data API request timed out")
        return []
    except Exception as e:
        logger.warning("Data API request failed: %s", e)
        return []


def apply_size_limits(size: float, multiplier: float, min_size: float, max_size: float) -> float:
    """Scale and clamp size."""
    s = size * multiplier
    s = max(min_size, s)
    s = min(max_size, s)
    return round(s, 2)


async def run_copy_loop() -> None:
    target = (os.getenv("COPY_TARGET_WALLET") or "").strip()
    if not target or not target.startswith("0x"):
        logger.error("Set COPY_TARGET_WALLET to the Polymarket profile address (0x...) to copy.")
        sys.exit(1)

    poll_sec = float(os.getenv("COPY_POLL_SEC", "10"))
    if poll_sec < 1:
        poll_sec = 1
    multiplier = float(os.getenv("COPY_SIZE_MULTIPLIER", "1.0"))
    min_size = float(os.getenv("COPY_MIN_SIZE", "1.0"))
    max_size = float(os.getenv("COPY_MAX_SIZE", "100.0"))
    dry_run = os.getenv("COPY_DRY_RUN", "").strip() == "1"

    seen: set[str] = set()

    logger.info(
        "Copy trading: target=%s poll=%.0fs mult=%.2f size=[%.1f, %.1f] dry_run=%s",
        target[:10] + "..." + target[-6:],
        poll_sec,
        multiplier,
        min_size,
        max_size,
        dry_run,
    )

    async with aiohttp.ClientSession() as session:
        while True:
            trades = await fetch_trades_for_user(session, target)
            for t in reversed(trades):
                key = _trade_key(t)
                if key in seen:
                    continue
                seen.add(key)

                asset = (t.get("asset") or "").strip()
                side = (t.get("side") or "").upper()
                try:
                    price = float(t.get("price", 0))
                    size = float(t.get("size", 0))
                except (TypeError, ValueError):
                    continue

                if not asset or side not in ("BUY", "SELL") or price <= 0 or size <= 0:
                    continue

                copy_size = apply_size_limits(size, multiplier, min_size, max_size)
                title = (t.get("title") or t.get("name") or "")[:50]
                logger.info(
                    "New trade: %s %.2f @ %.4f | %s | %s",
                    side,
                    size,
                    price,
                    title or asset[:24] + "...",
                    "dry-run (skip)" if dry_run else "placing...",
                )

                if dry_run:
                    continue

                result = await place_order(
                    session,
                    token_id=asset,
                    side=side,
                    price=price,
                    size=copy_size,
                    post_only=False,
                    tick_size=0.01,
                    neg_risk=True,
                )
                if result.get("ok"):
                    logger.info("Placed copy order: %s %.2f @ %.4f -> %s", side, copy_size, price, result.get("data", {}).get("orderID", ""))
                else:
                    logger.warning("Copy order failed: %s", result.get("data", result))

            await asyncio.sleep(poll_sec)


def main() -> None:
    asyncio.run(run_copy_loop())


if __name__ == "__main__":
    main()
