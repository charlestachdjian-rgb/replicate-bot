"""
1-hour trial: collect all trades from a target user at 1s poll interval.
No orders placed — only records every trade with the data needed to copy them.

Output:
  - baguette_trial_trades.jsonl  — one JSON object per line (each trade, full API fields)
  - baguette_trial_summary.json  — written at end: count, duration, trade list summary

Run:
  python copy_trade_trial.py
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import aiohttp

DATA_API_BASE = "https://data-api.polymarket.com"
TRADES_URL = f"{DATA_API_BASE}/trades"

# Target wallet (override with TRIAL_TARGET_WALLET env)
TARGET_WALLET = os.getenv("TRIAL_TARGET_WALLET", "0xe00740bce98a594e26861838885ab310ec3b548c")
POLL_SEC = 1
DURATION_SEC = int(os.getenv("TRIAL_DURATION_SEC", "3600"))  # default 1 hour; set for short test

ROOT = Path(__file__).resolve().parent
OUT_JSONL = ROOT / "baguette_trial_trades.jsonl"
OUT_SUMMARY = ROOT / "baguette_trial_summary.json"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def trade_key(t: dict) -> str:
    """Unique key for a trade."""
    tx = t.get("transactionHash") or ""
    ts = t.get("timestamp") or 0
    asset = t.get("asset") or ""
    side = t.get("side") or ""
    price = t.get("price")
    size = t.get("size")
    return f"{tx}|{ts}|{asset}|{side}|{price}|{size}"


def trade_record_for_copy(t: dict) -> dict:
    """All fields we need to copy this trade (and extras for context)."""
    ts = t.get("timestamp")
    # API may return seconds or ms; treat as seconds if < 1e12
    ts_sec = (ts / 1000.0) if ts and ts > 1e12 else (ts or 0)
    return {
        "timestamp": ts,
        "timestamp_iso": datetime.fromtimestamp(ts_sec, tz=timezone.utc).isoformat() if ts else None,
        "transactionHash": t.get("transactionHash"),
        "side": t.get("side"),
        "price": t.get("price"),
        "size": t.get("size"),
        "asset": t.get("asset"),           # token_id for CLOB
        "conditionId": t.get("conditionId"),
        "outcome": t.get("outcome"),
        "outcomeIndex": t.get("outcomeIndex"),
        "title": t.get("title"),
        "name": t.get("name"),
        "slug": t.get("slug"),
        "eventSlug": t.get("eventSlug"),
        "proxyWallet": t.get("proxyWallet"),
    }


async def fetch_trades(session: aiohttp.ClientSession, user: str) -> list[dict]:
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


async def run_trial() -> None:
    seen: set[str] = set()
    collected: list[dict] = []
    start = datetime.now(timezone.utc)
    start_mono = time.monotonic()
    poll_count = 0

    logger.info("Trial: target=%s, poll=%ss, duration=%ss. Output: %s", TARGET_WALLET[:10] + "..." + TARGET_WALLET[-6:], POLL_SEC, DURATION_SEC, OUT_JSONL)

    async with aiohttp.ClientSession() as session:
        while (time.monotonic() - start_mono) < DURATION_SEC:
            poll_count += 1
            trades = await fetch_trades(session, TARGET_WALLET)
            for t in reversed(trades):
                key = trade_key(t)
                if key in seen:
                    continue
                seen.add(key)
                record = trade_record_for_copy(t)
                collected.append(record)
                with open(OUT_JSONL, "a", encoding="utf-8") as f:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
                logger.info(
                    "Trade #%d: %s %.2f @ %.4f | %s",
                    len(collected),
                    record.get("side"),
                    record.get("size"),
                    record.get("price"),
                    (record.get("title") or record.get("name") or record.get("asset", "")[:24])[:50],
                )

            if poll_count % 60 == 0:
                elapsed = time.monotonic() - start_mono
                logger.info("Poll %d | elapsed %.0fs | trades so far: %d", poll_count, elapsed, len(collected))

            await asyncio.sleep(POLL_SEC)

    finish = datetime.now(timezone.utc)
    duration_sec = (finish - start).total_seconds()

    summary = {
        "target_wallet": TARGET_WALLET,
        "start_iso": start.isoformat(),
        "end_iso": finish.isoformat(),
        "duration_sec": duration_sec,
        "poll_interval_sec": POLL_SEC,
        "poll_count": poll_count,
        "total_trades": len(collected),
        "trades": collected,
    }
    with open(OUT_SUMMARY, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    logger.info("Trial finished. Duration %.0fs, polls %d, trades collected %d. Summary: %s", duration_sec, poll_count, len(collected), OUT_SUMMARY)
    print(f"\nDone. Collected {len(collected)} trades in {duration_sec:.0f}s.")
    print(f"  Raw trades (one per line): {OUT_JSONL}")
    print(f"  Summary + full trade list: {OUT_SUMMARY}")


def main() -> None:
    if OUT_JSONL.exists():
        OUT_JSONL.unlink()
    asyncio.run(run_trial())


if __name__ == "__main__":
    main()
