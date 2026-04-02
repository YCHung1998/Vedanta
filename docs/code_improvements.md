# Vedanta — 程式碼改善建議

> 觀點：嚴謹後端工程師 × 量化交易員  
> 最後更新：2026-04-03  
> 優先級：P0（立即修）→ P1（本週）→ P2（本月）

---

## P0：高風險 Bug（可能導致回測結論錯誤或實盤虧損）

---

### [P0-1] `smartmoney.py` — HMA 出場條件邏輯錯誤

**問題**：出場條件使用 `or`，導致任何一根 HMA 趨緩的 K 棒都會強制平倉，出場過早。

```python
# 現況（錯誤）
if (curr_close < curr_vegas1_ema and prev_close >= prev_vegas1_ema) or \
   (curr_main_hull - prev_main_hull <= hma_trend_threshold):
    exit_signal = True

# 修正：兩個條件同時成立才出場
if (curr_close < curr_vegas1_ema and prev_close >= prev_vegas1_ema) and \
   (curr_main_hull - prev_main_hull <= hma_trend_threshold):
    exit_signal = True
```

---

### [P0-2] `TurtleMACDTimeZoneFilter.py` — 時區硬編碼，夏令時 Bug

**問題**：UTC 時間轉換使用固定 `Asia/Taipei`，但台灣無夏令時，在判斷其他時區（如歐美）時會出錯。且時區過濾條件寫死在策略內，無法在優化時調整。

```python
# 現況
import pytz
taipei_tz = pytz.timezone('Asia/Taipei')
# ... 硬編碼 22:00-24:00 UTC

# 修正：時區作為參數傳入
def get_signals(
    symbol, interval, end_time, limit=300,
    entry_tz: str = "UTC",      # ← 新增
    entry_hour_start: int = 22, # ← 新增
    entry_hour_end: int = 24,   # ← 新增
    **params
):
    tz = pytz.timezone(entry_tz)
    df['local_hour'] = df['timestamp'].dt.tz_localize('UTC').dt.tz_convert(tz).dt.hour
    df['in_window'] = (df['local_hour'] >= entry_hour_start) & (df['local_hour'] < entry_hour_end)
```

---

### [P0-3] `BTC_FVG.py` — FVG 訊號未位移，存在未來函數

**問題**：FVG（Fair Value Gap）在第 i 根 K 棒結束後才能確認，但進場訊號卻在同一根 K 棒使用，產生前視偏差（Look-Ahead Bias）。

```python
# 現況（有未來函數）
df.loc[fvg_mask, 'signal'] = 1  # 在第 i 棒確認 FVG 並同時進場

# 修正：訊號位移一棒
df['signal'] = df['signal'].shift(1).fillna(0)
```

---

### [P0-4] `refactor_telegram_message_bot_vegas.py` — ThreadPool 無例外處理

**問題**：`future.result()` 未被 try-except 包覆，任何一個 symbol 的 API 失敗會導致整個掃描中斷。

```python
# 現況
for future in as_completed(futures):
    signal_type, value = future.result()  # 無防護

# 修正
for future in as_completed(futures):
    symbol = futures[future]
    try:
        signal_type, value = future.result()
    except Exception as e:
        logger.warning(f"[{symbol}] 掃描失敗：{e}")
        continue
```

---

## P1：架構問題（影響可維護性、實盤穩定性）

---

### [P1-1] `online/auto_trade_future.py` — 無訂單確認與重試機制

**問題**：市價下單後沒有驗證成交，網路閃斷時可能產生重複開倉或虛假進場。

```python
# 現況
client.create_market_buy_order(symbol, amount)
# 直接繼續執行，未確認成交

# 改善方向
import time

def place_and_confirm(client, symbol, side, amount, max_retries=3, timeout=10):
    order = client.create_order(symbol=symbol, type='MARKET', side=side, amount=amount)
    
    for _ in range(max_retries):
        time.sleep(1)
        filled = client.fetch_order(order['id'], symbol)
        if filled['status'] == 'closed':
            return filled
    
    raise RuntimeError(f"訂單 {order['id']} 未於 {timeout}s 內成交")
```

---

### [P1-2] `MPOA.py` — 優化快取非執行緒安全

**問題**：`self._pp_score_cache` 為普通 dict，在 `n_jobs > 1` 平行執行時會產生 Race Condition。

```python
# 現況
self._pp_score_cache = {}

# 修正：使用 Manager dict 或加鎖
from multiprocessing import Manager
from threading import Lock

class FlexibleStrategyOptimizer:
    def __init__(self, config):
        self._cache_lock = Lock()
        self._pp_score_cache = {}
    
    def _get_cached_score(self, key):
        with self._cache_lock:
            return self._pp_score_cache.get(key)
    
    def _set_cached_score(self, key, value):
        with self._cache_lock:
            self._pp_score_cache[key] = value
```

---

### [P1-3] `ehutils/kline.py` — 無分頁，資料量上限 1000 根

**問題**：`limit` 最大 1000，EMA(676) + Vegas 策略需要 700+ 根初始化，300 根根本不夠回測長期趨勢。

```python
# 新增分頁抓取函式
def get_binance_kline_chunked(
    symbol: str,
    interval: str,
    end_time: datetime,
    limit: int = 3000,
) -> pd.DataFrame:
    """支援超過 1000 根的 K 線抓取（自動分頁）"""
    all_dfs = []
    current_end = end_time
    remaining = limit
    
    while remaining > 0:
        batch = min(1000, remaining)
        df = get_binance_kline(symbol, interval, current_end, batch)
        if df.empty:
            break
        all_dfs.append(df)
        remaining -= len(df)
        current_end = df['timestamp'].iloc[0] - timedelta(seconds=1)
        if len(df) < batch:
            break
    
    if not all_dfs:
        return pd.DataFrame()
    
    result = pd.concat(all_dfs[::-1]).drop_duplicates('timestamp').reset_index(drop=True)
    return result
```

---

### [P1-4] 策略缺乏標準基礎類別，介面不一致

**問題**：各策略函式簽名略有差異，Backtester 無法驗證輸出格式，難以批次切換策略。

```python
# 建議在 Technicalindicatorstrategy/__init__.py 中定義
from abc import ABC, abstractmethod
from datetime import datetime
import pandas as pd

REQUIRED_SIGNAL_COLS = ['timestamp', 'open', 'high', 'low', 'close', 'signal', 'position']

def validate_signals(df: pd.DataFrame) -> None:
    missing = [c for c in REQUIRED_SIGNAL_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"策略輸出缺少欄位：{missing}")
    if not df['signal'].isin([-1, 0, 1]).all():
        raise ValueError("signal 欄位值域必須為 {-1, 0, 1}")
    if not df['position'].isin([-1, 0, 1]).all():
        raise ValueError("position 欄位值域必須為 {-1, 0, 1}")
```

---

## P2：效能與程式品質改善

---

### [P2-1] K 線資料快取，優化時減少重複 API 呼叫

```python
from functools import lru_cache

@lru_cache(maxsize=64)
def get_binance_kline_cached(symbol: str, interval: str, end_time_str: str, limit: int):
    """
    用 end_time_str（ISO 格式字串）作為快取 key，
    同一組參數在 500 次 Optuna trial 中只呼叫 API 一次。
    """
    end_time = datetime.fromisoformat(end_time_str)
    return get_binance_kline(symbol, interval, end_time, limit)
```

**預估效益**：優化 500 trials 時，API 呼叫從 500 次降為 1 次，速度提升 10–50x。

---

### [P2-2] 向量化指標計算，取代逐行迴圈

BTC_FVG.py 和部分策略存在 Python-level for loop 計算指標，效能差。

```python
# 慢：逐行計算 RSI
for i in range(len(df)):
    ...

# 快：向量化（使用 ta 庫）
from ta.momentum import RSIIndicator

df['rsi'] = RSIIndicator(df['close'], window=rsi_period).rsi()
```

---

### [P2-3] 統一日誌，取代 print()

```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
)
logger = logging.getLogger(__name__)

# 取代 print(f"進場：{price}")
logger.info(f"進場：price={price:.4f}, position={position}")
```

---

### [P2-4] 消除 Magic Numbers

| 位置 | 硬編碼值 | 建議改法 |
|------|---------|---------|
| `TurtleMACDTimeZoneFilter.py` | lookback=22 | 函式參數 `entry_lookback=22` |
| `vegas.py` | EMA 144, 169 | 函式參數 `ema1=144, ema2=169` |
| `BTC_FVG.py` | ATR 倍數 4.3 | 函式參數 `atr_tp_mult=4.3` |
| `MPOA.py` | weights 0.4/0.4/0.2 | config dict 傳入 |
| `refactor_telegram_message_bot_vegas.py` | workers=10 | 建構子參數 `max_workers=10` |

---

## 回測引擎精確度改善（中長期）

### [Enhancement-1] 逐棒未實現盈虧追蹤

目前 `equity_curve` 僅在平倉時更新，持倉期間顯示為平線，不反映真實波動。

```python
# 在持倉期間每棒更新 unrealized P&L
if entry_position != 0:
    if entry_position == 1:
        unrealized = (current_close - entry_price) / entry_price * leverage * capital_used
    else:
        unrealized = (entry_price - current_close) / entry_price * leverage * capital_used
    equity_curve.append(current_equity + unrealized)
else:
    equity_curve.append(current_equity)
```

### [Enhancement-2] Walk-Forward 驗證，防止過度擬合

```python
def walk_forward_backtest(df, strategy_func, params, window=252, step=63):
    """
    訓練集：最近 window 根 K 棒
    測試集：接下來 step 根 K 棒
    滾動前進，合併所有測試期結果
    """
    results = []
    for i in range(0, len(df) - window - step, step):
        train_df = df.iloc[i : i + window]
        test_df  = df.iloc[i + window : i + window + step]
        
        # 在訓練集優化參數（或使用固定 params）
        test_signals = strategy_func(test_df, **params)
        result = backtest_signals(test_signals, **backtest_params)
        results.append(result)
    
    return results
```

### [Enhancement-3] Monte Carlo 最大回撤壓力測試

```python
def monte_carlo_max_drawdown(trade_returns: list, n_sim: int = 1000) -> float:
    """
    打亂交易報酬順序，模擬不同入場序列下的最大回撤分佈。
    回傳 95th percentile 最差情境回撤。
    """
    trade_returns = np.array(trade_returns)
    mdd_samples = []
    
    for _ in range(n_sim):
        shuffled = np.random.permutation(trade_returns)
        equity = np.cumprod(1 + shuffled)
        peak = np.maximum.accumulate(equity)
        drawdowns = (equity / peak) - 1
        mdd_samples.append(drawdowns.min())
    
    return float(np.percentile(mdd_samples, 95))
```

---

## 改善優先順序總覽

| 優先級 | 項目 | 預估工時 | 影響 |
|--------|------|---------|------|
| P0 | smartmoney.py 邏輯 Bug | 30 分鐘 | 回測結論錯誤 |
| P0 | FVG 未來函數 | 30 分鐘 | 回測結論錯誤 |
| P0 | 時區硬編碼 | 1 小時 | 策略訊號偏差 |
| P0 | ThreadPool 例外處理 | 30 分鐘 | 掃描服務崩潰 |
| P1 | 訂單確認機制 | 3 小時 | 實盤重複開倉風險 |
| P1 | MPOA 執行緒安全 | 2 小時 | 優化結果不可靠 |
| P1 | K 線分頁抓取 | 2 小時 | 長週期策略數據不足 |
| P1 | 策略輸出驗證 | 1 小時 | 早期發現格式錯誤 |
| P2 | K 線快取 | 2 小時 | 優化速度 10–50x |
| P2 | 向量化指標 | 4 小時 | 回測速度 10x |
| P2 | 統一日誌 | 2 小時 | 可觀測性 |
