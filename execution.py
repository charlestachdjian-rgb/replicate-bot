"""
Minimal CLOB execution for Replicate Bot: place orders via Polymarket py-clob-client.
Uses .env: POLY_PRIVATE_KEY, POLY_FUNDER, POLY_SIGNATURE_TYPE, POLY_CHAIN_ID.
"""
from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path
from typing import Any

import aiohttp

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

if load_dotenv is not None:
    load_dotenv(Path(__file__).resolve().parent / ".env")

CLOB_BASE = "https://clob.polymarket.com"
_clob_client: Any = None

logger = logging.getLogger(__name__)


def _get_clob_client():
    """Lazy-init ClobClient from .env."""
    global _clob_client
    if _clob_client is not None:
        return _clob_client
    from py_clob_client.client import ClobClient

    pk = (os.getenv("POLY_PRIVATE_KEY") or os.getenv("PRIVATE_KEY") or "").strip()
    if pk.startswith("0x"):
        pk = pk[2:]
    if not pk:
        raise RuntimeError("POLY_PRIVATE_KEY or PRIVATE_KEY required in .env for live orders")
    host = CLOB_BASE
    chain_id = int(os.getenv("POLY_CHAIN_ID", "137"))
    sig_type = int(os.getenv("POLY_SIGNATURE_TYPE", "0"))
    funder = (os.getenv("POLY_FUNDER") or "").strip() or None
    _clob_client = ClobClient(host, key=pk, chain_id=chain_id, signature_type=sig_type, funder=funder)
    _clob_client.set_api_creds(_clob_client.create_or_derive_api_creds())
    return _clob_client


def _place_order_sync(
    token_id: str, side: str, price: float, size: float,
    tick_size: float, neg_risk: bool, post_only: bool = True,
) -> dict[str, Any]:
    """Sync: create and post one order via py-clob-client."""
    from py_clob_client.clob_types import OrderArgs, OrderType, PartialCreateOrderOptions
    from py_clob_client.order_builder.constants import BUY, SELL

    client = _get_clob_client()
    side_const = BUY if side.upper() == "BUY" else SELL
    options = PartialCreateOrderOptions(tick_size=str(tick_size), neg_risk=neg_risk)
    order_args = OrderArgs(token_id=token_id, price=price, size=size, side=side_const)
    try:
        resp = client.create_and_post_order(
            order_args, options=options, order_type=OrderType.GTC, post_only=post_only,
        )
    except TypeError:
        resp = client.create_and_post_order(order_args, options=options)
    return {"ok": getattr(resp, "success", resp.get("success", False)), "data": resp}


async def place_order(
    session: aiohttp.ClientSession,
    token_id: str,
    side: str,
    price: float,
    size: float,
    post_only: bool = True,
    tick_size: float = 0.01,
    neg_risk: bool = True,
    api_key: str | None = None,
    api_secret: str | None = None,
    api_passphrase: str | None = None,
) -> dict[str, Any]:
    """Place a single order on Polymarket CLOB. Uses .env credentials."""
    loop = asyncio.get_event_loop()
    try:
        result = await loop.run_in_executor(
            None,
            lambda: _place_order_sync(token_id, side, price, size, tick_size, neg_risk, post_only),
        )
    except Exception as e:
        logger.exception("place_order failed: %s", e)
        return {"ok": False, "status": 0, "data": {"error": str(e)}}
    ok = result.get("ok", False)
    data = result.get("data", {})
    if ok:
        logger.info("Order placed: %s %.2f @ %.4f -> %s", side, size, price, data.get("orderID", ""))
    else:
        logger.warning("Order rejected: %s", data)
    return {"ok": ok, "status": 200 if ok else 400, "data": data}
