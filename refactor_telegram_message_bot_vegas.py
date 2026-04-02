import os
import time
from datetime import datetime
import requests
from binance.client import Client
from dotenv import load_dotenv
from absl import logging

# Assuming 'Technicalindicatorstrategy' is a local module
from Technicalindicatorstrategy import (
    vegas,
    turtle_strategy_filter
)

from concurrent.futures import ThreadPoolExecutor, as_completed


setup_logging = logging.set_verbosity
setup_logging(logging.INFO)


class CryptoVegasScanner:
    """
    A tool to scan top crypto symbols and
    send Vegas trading signals to Telegram.
    """

    def __init__(
        self,
        top_symbols_limit: int = 100,
        interval: str = '1h',
        end_time: datetime = datetime.now()
    ):
        """Initializes the scanner with API clients and configuration.

        Args:
            top_symbols_limit: The number of top trading pairs to analyze.
            interval: The time interval for klines data (e.g., '1h', '4h').
        """
        load_dotenv()

        self.api_key = os.getenv("BINANCE_API_KEY")
        self.api_secret = os.getenv("BINANCE_API_SECRET")
        self.telegram_token = os.getenv("TELEGRAM_TOKEN")
        self.telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID")

        # Instantiate Binance client. API keys are optional for public data.
        self.binance_client = Client(self.api_key or '', self.api_secret or '')

        self.top_symbols_limit = top_symbols_limit
        self.interval = interval
        self.end_time = end_time

    def _send_telegram_message(self, message: str) -> None:
        """Sends a message to a Telegram chat.

        Args:
            message: The message string to be sent. Supports Markdown.
        """
        if not self.telegram_token or not self.telegram_chat_id:
            print(
                "Error: TELEGRAM_TOKEN or TELEGRAM_CHAT_ID is not set."
                " Message not sent."
            )
            return

        api_url = (
            f'https://api.telegram.org/bot{self.telegram_token}/sendMessage'
        )
        try:
            response = requests.post(api_url, json={
                'chat_id': self.telegram_chat_id,
                'text': message,
                'parse_mode': 'Markdown'
            })
            print(f"Telegram API response: {response.text}")
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            print(f"Failed to send Telegram message: {e}")

    def _get_top_symbols(self, quote_asset: str = 'USDT') -> list[str]:
        """Fetches a list of top symbols by quote volume, filtered
        for USDT pairs.

        Args:
            quote_asset: The quote asset to filter by (e.g., 'USDT').

        Returns:
            A list of symbol names.
        """
        try:
            tickers = self.binance_client.get_ticker()
            usdt_pairs = [
                t for t in tickers if t['symbol'].endswith(quote_asset)
                and not t['symbol'].endswith('BULLUSDT')
                and not t['symbol'].endswith('BEARUSDT')
            ]
            sorted_pairs = sorted(
                usdt_pairs, key=lambda x: float(x['quoteVolume']),
                reverse=True
            )
            return [t['symbol'] for t in sorted_pairs[:self.top_symbols_limit]]
        except Exception as e:
            print(f"Failed to fetch top symbols: {e}")
            return []

    def analyze_symbol(self, interval, symbol, end_time):
        try:
            # Assuming 'vegas' module and its 'get_signals'
            # method are implemented correctly.
            result = vegas.get_signals(
                symbol=symbol,
                interval=interval,
                end_time=end_time,
                limit=1000
            ).tail(1) # noqa
            # result = turtle_strategy_filter.get_signals(
            #     symbol=symbol,
            #     interval=interval,
            #     end_time=end_time,
            #     limit=1000
            # ).tail(1)

            if result["signal"].values[0] == 1:
                long_type = (
                    result["long_type"].values[0]
                    if "long_type" in result.columns else "N/A"
                )
                print(f"{symbol} has a long signal - {long_type}")
                # long_symbols.append(f"{symbol} ({long_type})")
                return ("long", f"{symbol} ({result['long_type'].values[0]})")
            elif result["signal"].values[0] == -1:
                short_type = (
                    result["short_type"].values[0]
                    if "short_type" in result.columns else "N/A"
                )
                print(f"{symbol} has a short signal - {short_type}")
                # short_symbols.append(f"{symbol} ({short_type})")
                return (
                    "short", f"{symbol} ({result['short_type'].values[0]})"
                )
            else:
                print(f"{symbol} has no signal.")
                return (None, None)
        except Exception as e:
            print(f"Analysis failed for {symbol}: {e}")
            return (None, None)

    def run_scanner(self, end_time=None) -> None:
        """Drives the entire process: fetching, analyzing, and notifying."""
        long_symbols = []
        short_symbols = []
        top_symbols = self._get_top_symbols()
        if not end_time:
            end_time = self.end_time
        logging.info("Starting crypto Vegas scanner End Time: %s", end_time)

        if not top_symbols:
            self._send_telegram_message(
                "❌ Failed to retrieve top symbols. No analysis performed."
            )
            return

        with ThreadPoolExecutor(max_workers=10) as executor:  # 可調整 max_workers
            futures = {
                executor.submit(
                    self.analyze_symbol,
                    self.interval, symbol, self.end_time
                ): symbol
                for symbol in top_symbols
            }

            for future in as_completed(futures):
                symbol = futures[future]
                try:
                    signal_type, value = future.result()
                except Exception as e:
                    print(f"[WARNING] {symbol} 掃描失敗：{e}")
                    continue
                if signal_type == "long":
                    long_symbols.append(value)
                elif signal_type == "short":
                    short_symbols.append(value)

            # Add a small delay to avoid hitting rate limits.
            time.sleep(0.5)

        # Compile and send the final message.
        message = ""
        if long_symbols:
            message += (
                "📈 *Symbols with a Vegas long signal:*\n"
                + "\n".join(long_symbols)
                + "\n\n"
            )
        if short_symbols:
            message += (
                "📉 *Symbols with a Vegas short signal:*\n"
                + "\n".join(short_symbols)
            )

        if not message:
            message = (
                "❌ No symbols currently meet the Vegas trading conditions."
            )
        self._send_telegram_message(message)


if __name__ == "__main__":
    scanner = CryptoVegasScanner(top_symbols_limit=100)
    # END_DATE = datetime(2025, 7, 22).date()
    END_DATE = None
    scanner.run_scanner(end_time=END_DATE)
