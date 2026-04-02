# Vedanta 快速上手指南

> 給新成員的 5 分鐘入門，讀完就能跑起第一個回測。

---

## 1. 環境安裝（3 步驟）

```bash
# 步驟 1：Clone 專案
git clone <repo-url> && cd Vedanta

# 步驟 2：安裝相依套件
pip install -r requirements.txt

# 步驟 3：設定環境變數（複製範本後填入你的金鑰）
cp .env.example .env
# 編輯 .env，填入 BINANCE_API_KEY、BINANCE_API_SECRET、TELEGRAM_TOKEN 等
```

> 若使用 uv：`uv sync` 取代步驟 2。

---

## 2. 跑第一個回測

複製以下程式碼，直接執行：

```python
from datetime import datetime
from Technicalindicatorstrategy.BTC_FVG import get_signals
from Backtest.backtest import backtest_signals

# 抓資料 + 產生訊號
end_time = datetime(2024, 12, 31)
df = get_signals(symbol="BTCUSDT", interval="1h", end_time=end_time, limit=2000)

# 執行回測
result = backtest_signals(
    df,
    initial_capital=100_000,
    fee_rate=0.0005,
    leverage=1,
    allow_short=True,
    interval="1h"
)

# 印出績效摘要
print(result['Overview performance'])
print(result['Risk/performance ratios'])
```

---

## 3. 看懂回測結果

| 指標 | 代表意義 | 經驗法則 |
|------|----------|----------|
| **Sharpe Ratio** | 每承擔一單位風險所獲得的超額報酬。考慮所有波動（含上漲）。 | > 1.0 可接受；> 2.0 優秀 |
| **Max Drawdown (MDD)** | 策略從高點到低點的最大虧損幅度。衡量最壞情境下你會虧多少。 | 絕對值越小越好；> 30% 需重新評估 |
| **Profit Factor** | 總獲利 / 總虧損。> 1 代表策略長期有正期望值。 | > 1.5 為健康水位 |
| **Win Rate** | 獲利交易佔總交易次數的比例。 | 不能單看，需搭配 Profit Factor |
| **Expectancy** | 每筆交易的平均期望報酬（加權後）。 | 正值即代表長期可獲利 |

---

## 4. 新增自己的策略（最小範例模板）

建立 `Technicalindicatorstrategy/my_strategy.py`，貼入以下模板後修改邏輯：

```python
import pandas as pd
from datetime import datetime
from ehutils.kline import get_binance_kline

def get_signals(symbol: str, interval: str, end_time: datetime, limit: int = 500) -> pd.DataFrame:
    df = get_binance_kline(symbol, interval, end_time, limit)
    df = df.copy()

    # 在這裡加入你的指標計算
    df['ema20'] = df['close'].ewm(span=20, adjust=False).mean()

    # 產生訊號（1=做多, -1=做空, 0=觀望）
    df['signal'] = 0
    df['position'] = 0
    df.loc[df['close'] > df['ema20'], 'signal'] = 1
    df.loc[df['close'] > df['ema20'], 'position'] = 1
    df.loc[df['close'] < df['ema20'], 'signal'] = -1
    df.loc[df['close'] < df['ema20'], 'position'] = -1

    # 消除前視偏差：訊號延遲一根 K 棒
    df['signal'] = df['signal'].shift(1).fillna(0).astype(int)

    return df
```

接著在回測中替換 `get_signals` 的 import 即可。

---

## 5. 開實盤前必做的 3 件事

**第一：在測試網路驗證**

```python
# .env 中設定
BINANCE_TESTNET_MODE=True
```

在 `online/auto_trade_future.py` 以 testnet 跑至少 3 天，確認訂單正常送出與平倉。

**第二：用 validate_signals() 檢查策略輸出格式**

```python
from Technicalindicatorstrategy import validate_signals

df_signals = my_strategy.get_signals(...)
validate_signals(df_signals)  # 若格式錯誤會拋出 ValueError
```

**第三：跑 Monte Carlo 壓力測試，評估最壞情境 MDD**

```python
from Backtest.backtest import backtest_signals, monte_carlo_max_drawdown

result = backtest_signals(df, initial_capital=100_000, interval="1h")
mc = monte_carlo_max_drawdown(result, n_sim=1000, seed=42)
print(f"95th percentile 最差 MDD：{mc['p95_mdd']:.2%}")
# 若 p95_mdd < -0.3，建議縮小倉位或調整策略
```
