# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Setup

```bash
# Install dependencies
pip install -r requirements.txt

# Or with uv
uv sync
```

Copy `.env-example` to `.env` and fill in API keys before running live trading or fetching live data.

## Running

- **Backtesting**: Open `backtest_usage.ipynb` or run a strategy runner script directly (e.g. `turtle_run.py`)
- **Live trading**: `python run.py` (testnet) or `python turtle_run.py` / `python vegas_run.py`
- **Telegram bot**: `python telegram_message_bot_turtle.py`
- **Parameter optimization**: `python run_fvg_rsi_optimization.py` or open the optimization notebooks

No test suite exists. Validation is done via Jupyter notebooks.

## Architecture

Vedanta is a crypto trading framework with three phases: signal generation → backtesting → live deployment.

### Core flow

```
Binance K-line data (ehutils/kline.py)
    → Strategy signal generation (Technicalindicatorstrategy/)
    → Backtest engine (Backtest/backtest.py)
    → Visualization (Plot/plot.py)
    → [Optional] Live trading (online/)
```

### Strategy contract

Every strategy in `Technicalindicatorstrategy/` must expose a function that returns a DataFrame with `signal` and `position` columns:
- `signal`: 1 (long entry), -1 (short entry), 0 (flat)
- `position`: current holding direction

Reference `Technicalindicatorstrategy/testsma.py` as the canonical minimal example.

### Key modules

| Module | Role |
|--------|------|
| `Backtest/backtest.py` | Simulates trades, computes PnL, Sharpe ratio, max drawdown, win rate |
| `online/auto_trade_future.py` | Futures auto-trading — handles leverage, margin, stop-loss/take-profit orders |
| `online/auto_trade.py` | Spot auto-trading |
| `Plot/plot.py` | Equity curve, price chart with trade markers, return distribution |
| `ehutils/kline.py` | Fetches OHLCV data from Binance via `ccxt` |
| `Multi_parameter_optimization_analysis/MPOA.py` | Grid/exhaustive parameter sweep |

### Environment variables (`.env`)

| Variable | Purpose |
|----------|---------|
| `BINANCE_API_KEY` / `BINANCE_SECRET_KEY` | Spot trading |
| `BINANCE_FUTURE_API_KEY` / `BINANCE_FUTURE_SECRET_KEY` | Futures trading |
| `TESTNET` | Set `True` to use Binance testnet |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | Telegram alert notifications |
| `GEMINI_API_KEY` | Google Gemini AI for news/sentiment analysis |

### PINE scripts

`PINE/` contains TradingView Pine Script equivalents of Python strategies (BTC_FVG, FVG_RSI, OTTEMA20). These are reference implementations — the authoritative logic lives in the Python files.

### Upstream

This is a fork of `https://github.com/skywalker0803r/Vedanta.git`. The fork lives at `https://github.com/YCHung1998/Vedanta.git`.
