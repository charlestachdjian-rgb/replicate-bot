# Replicate Bot

Replicate (copy-trade) a Polymarket account: poll their trades and place matching orders on your account. Optionally run a 1-hour trial to collect trade data only.

## Setup

```bash
cd replicate-bot
pip install -r requirements.txt
cp .env.example .env
# Edit .env: POLY_PRIVATE_KEY, COPY_TARGET_WALLET (and POLY_FUNDER if using Magic/browser wallet)
```

## Scripts

- **copy_trade.py** — Live copy trading. Polls the target wallet every `COPY_POLL_SEC` seconds and places the same orders on your account. Set `COPY_TARGET_WALLET` to the Polymarket profile address (0x...) to copy. Use `COPY_DRY_RUN=1` to log only.
- **copy_trade_trial.py** — 1-hour trial: polls target every 1s and records all trades to `.jsonl` and summary JSON. No orders placed; no `.env` required for trial.

## Env (copy_trade.py)

| Variable | Description | Default |
|----------|-------------|---------|
| COPY_TARGET_WALLET | Profile address (0x...) to copy | required |
| COPY_POLL_SEC | Seconds between polls (min 1) | 10 |
| COPY_SIZE_MULTIPLIER | Scale size (e.g. 0.5 = half) | 1.0 |
| COPY_MIN_SIZE / COPY_MAX_SIZE | Size bounds | 1.0 / 100.0 |
| COPY_DRY_RUN | 1 = log only, no orders | off |

## License

MIT
