import requests
import pandas as pd
from functools import lru_cache
from datetime import (
    datetime,
    timedelta
)


def get_binance_kline(
    symbol: str,
    interval: str,
    end_time: datetime,
    limit: int = 300
) -> pd.DataFrame:
    base_url = "https://api.binance.com/api/v3/klines"
    end_timestamp = int(end_time.timestamp() * 1000)
    params = {
        "symbol": symbol.upper(),
        "interval": interval,
        "endTime": end_timestamp,
        "limit": limit
    }
    response = requests.get(base_url, params=params)
    response.raise_for_status()
    data = response.json()
    df = pd.DataFrame(data, columns=[
        "timestamp", "open", "high", "low", "close", "volume",
        "close_time", "quote_asset_volume", "number_of_trades",
        "taker_buy_base_asset_volume", "taker_buy_quote_asset_volume",
        "ignore"
    ])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
    df[["open", "high", "low", "close"]] = (
        df[["open", "high", "low", "close"]].astype(float)
    )
    return df[["timestamp", "open", "high", "low", "close"]]


@lru_cache(maxsize=64)
def get_binance_kline_cached(symbol: str, interval: str, end_time_str: str, limit: int):
    """
    LRU 快取版本，同樣參數只呼叫 API 一次。
    end_time 須轉為 ISO 字串作為 cache key。
    """
    end_time = datetime.fromisoformat(end_time_str)
    return get_binance_kline(symbol, interval, end_time, limit)


def get_binance_kline_chunked(symbol: str, interval: str, end_time, limit: int = 3000):
    """
    分頁抓取超過 1000 根的 K 線（Binance 單次上限 1000）。
    回傳合併後、依 timestamp 升序排列的 DataFrame。
    """
    all_dfs = []
    current_end = end_time
    remaining = limit

    while remaining > 0:
        batch = min(1000, remaining)
        df = get_binance_kline(symbol, interval, current_end, batch)
        if df is None or df.empty:
            break
        all_dfs.append(df)
        remaining -= len(df)
        # 往前滑動視窗
        current_end = df['timestamp'].iloc[0] - timedelta(seconds=1)
        if len(df) < batch:
            break

    if not all_dfs:
        return pd.DataFrame()

    result = pd.concat(all_dfs[::-1]).drop_duplicates('timestamp').reset_index(drop=True)
    return result


class KLineFetcher:
    """
    KLineFetcher is a class for fetching Kline (candlestick)
    data from cryptocurrency exchanges.
    """
    def set_parameters(
        self,
        symbol: str,
        interval: str, end_time: datetime, limit: int = 300
    ) -> dict:
        self.symbol = symbol.upper()
        self.interval = interval
        self.end_time = int(end_time.timestamp() * 1000)
        self.limit = limit

    def update_parameters(
        self,
        kwargs: dict
    ) -> None:
        """Updates the parameters for fetching Kline data."""
        for key, value in kwargs.items():
            setattr(self, key, value)
        # TODO

    def get_kline(self, source: str = 'binance'):
        if source == "binance":
            return self._get_binance_kline(
                symbol=self.symbol,
                interval=self.interval,
                end_time=self.end_time,
                limit=self.limit
            )

    def _get_binance_kline(
        self,
        symbol: str,
        interval: str,
        end_time: datetime,
        limit: int = 300
    ) -> pd.DataFrame:
        base_url = "https://api.binance.com/api/v3/klines"
        end_timestamp = int(end_time.timestamp() * 1000)
        params = {
            "symbol": symbol.upper(),
            "interval": interval,
            "endTime": end_timestamp,
            "limit": limit
        }
        response = requests.get(base_url, params=params)
        response.raise_for_status()
        data = response.json()
        df = pd.DataFrame(data, columns=[
            "timestamp", "open", "high", "low", "close", "volume",
            "close_time", "quote_asset_volume", "number_of_trades",
            "taker_buy_base_asset_volume", "taker_buy_quote_asset_volume",
            "ignore"
        ])
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
        df[["open", "high", "low", "close"]] = (
            df[["open", "high", "low", "close"]].astype(float)
        )
        return df[["timestamp", "open", "high", "low", "close"]]


if __name__ == "__main__":
    from print import pprint
    # Example usage
    df = get_binance_kline(
        symbol="BTCUSDT",
        interval="15m",
        end_time=datetime.now(),
        limit=1000
    )
    pprint(df.columns)
    pprint(df.loc[:10])
