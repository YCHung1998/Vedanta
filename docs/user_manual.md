# Vedanta — 使用說明書

> 目標讀者：量化研究員、交易員  
> 最後更新：2026-04-03

---

## 1. 環境安裝

### 1.1 系統需求

- Python 3.10+
- Binance 帳號（回測不需要，實盤需要 API Key）

### 1.2 安裝依賴

```bash
# 方式一：pip
pip install -r requirements.txt

# 方式二：uv（推薦，速度更快）
uv sync
```

### 1.3 設定環境變數

```bash
cp .env-example .env
```

編輯 `.env`，填入以下欄位：

```dotenv
# 現貨
BINANCE_API_KEY=xxx
BINANCE_SECRET_KEY=xxx

# 期貨
BINANCE_FUTURE_API_KEY=xxx
BINANCE_FUTURE_SECRET_KEY=xxx

# 使用測試網 (True/False)
TESTNET=True

# Telegram 推播（選填）
TELEGRAM_BOT_TOKEN=xxx
TELEGRAM_CHAT_ID=xxx

# Google Gemini AI（新聞情緒策略，選填）
GEMINI_API_KEY=xxx
```

> **安全提醒**：API Key 建議只開啟「讀取 + 交易」權限，**禁止提領**。

---

## 2. 快速開始

### 2.1 回測單一策略

```python
from datetime import datetime
from Technicalindicatorstrategy.vegas import get_signals
from Backtest.backtest import backtest_signals
from Plot.plot import plot_backtest_result

# 1. 取得策略訊號
df = get_signals(
    symbol="BTCUSDT",
    interval="4h",
    end_time=datetime.now(),
    limit=500
)

# 2. 執行回測
result = backtest_signals(
    df,
    initial_capital=1_000_000,
    fee_rate=0.0005,
    slippage_rate=0.001,
    leverage=1,
    stop_loss=0.05,
    take_profit=0.10,
    long_capital_ratio=0.95,
)

# 3. 顯示績效
print(result['Overview performance'])
print(result['Risk/performance ratios'])

# 4. 視覺化
plot_backtest_result(result)
```

完整示範請參考 `backtest_usage.ipynb`。

---

### 2.2 參數優化

```python
from Multi_parameter_optimization_analysis.MPOA import FlexibleStrategyOptimizer

config = {
    "strategy_path": "Technicalindicatorstrategy/vegas.py",
    "symbol": "BTCUSDT",
    "interval": "4h",
    "limit": 500,
    "backtest_params": {
        "initial_capital": 1_000_000,
        "fee_rate": 0.0005,
        "leverage": 1,
    },
    "optimize_params": {
        "ema1": {"type": "int", "low": 100, "high": 200},
        "ema2": {"type": "int", "low": 130, "high": 250},
    },
    "metric": "composite",       # composite / sharpe / sortino
    "direction": "maximize",
    "n_trials": 200,
}

optimizer = FlexibleStrategyOptimizer(config)
best_params, study = optimizer.run_optimization()
print("最佳參數：", best_params)
```

完整示範請參考 `TurtleMACDTimeZoneFilter_optimization_usage.ipynb`。

---

### 2.3 多參數分析

```python
# 見 Multi_parameter_optimization_analysis_usage.ipynb
# 包含 Pareto Front 可視化、參數重要性分析、相關性熱圖
```

---

### 2.4 啟動實盤（期貨測試網）

```bash
# 確認 .env 中 TESTNET=True
python turtle_run.py
```

```python
# turtle_run.py 核心邏輯
from online.auto_trade_future import auto_trade_futures
from Technicalindicatorstrategy.TurtleMACDTimeZoneFilter import get_signals

auto_trade_futures(
    symbol="BTC/USDT",
    interval="2h",
    leverage=7,
    strategy_func=get_signals,
    stop_loss=0.035,
    take_profit=0.035,
    long_capital_ratio=0.95,
    max_hold_bars=48,
)
```

> 測試網正常運行至少一週後，再切換 `TESTNET=False` 正式上線。

---

### 2.5 Telegram 訊號掃描

```bash
python refactor_telegram_message_bot_vegas.py
```

掃描 Binance 前 100 大 USDT 交易對，偵測 Vegas 策略訊號並推播到 Telegram。

---

## 3. 策略選擇指南

### 3.1 市場型態判斷

```
當前市場型態？
    ├─ 明確趨勢（ADX > 25，連續突破高低點）
    │    └─ 推薦：Vegas、TurtleMACDTimeZoneFilter、EMA、SMA
    │
    ├─ 橫盤震盪（ADX < 20，價格區間明確）
    │    └─ 推薦：Bollinger Bands、RSI、KD、Williams
    │
    ├─ 波動率放大（ATR 急升，重要事件前後）
    │    └─ 推薦：FVG+RSI、BTC_FVG
    │
    └─ 不確定
         └─ 先用 SMA 交叉作為基準策略，確認勝率後切換
```

### 3.2 各策略適用性

| 策略 | 推薦幣種 | 推薦週期 | 注意事項 |
|------|---------|---------|---------|
| `vegas` | BTC、ETH | 1h, 4h | EMA(144/169) 需要 300+ K 棒初始化 |
| `TurtleMACDTimeZoneFilter` | BTC、ETH | 2h, 4h | 有時區過濾，23:00 前後 UTC 才進場 |
| `smartmoney` | BTC | 4h, 1d | HMA 趨勢條件須謹慎調參 |
| `BTC_FVG` / `fvg_rsi_strategy_optimized` | BTC | 15m, 1h | ATR TP 倍率高，波動小的幣不適用 |
| `rsi` | 任意 | 1h | 純均值回歸，避免在趨勢市場使用 |
| `macd` | 任意 | 4h, 1d | 適合中長線確認 |

---

## 4. 回測績效指標解讀

```python
result['Overview performance']
# 總報酬率 / 年化報酬率 / 最大回撤 / 交易次數 / 勝率

result['Risk/performance ratios']
# Sharpe Ratio / Sortino Ratio / Calmar Ratio / Profit Factor
```

| 指標 | 達標門檻 | 說明 |
|------|---------|------|
| Sharpe Ratio | > 1.0 | 年化超額報酬 / 年化波動率，<0.5 表現差 |
| Sortino Ratio | > 1.5 | 只懲罰下行波動，更貼近交易者關心的指標 |
| Calmar Ratio | > 0.5 | 年化報酬 / 最大回撤，越高越好 |
| Profit Factor | > 1.5 | 總獲利 / 總虧損，<1 長期必虧 |
| Win Rate | > 45% | 勝率，需搭配盈虧比判斷 |
| Max Drawdown | < -30% | 超過此值需重新審視停損設定 |

> **重要**：Sharpe > 2 且 Max Drawdown < -15% 的策略才建議實盤部署。

---

## 5. 回測常見參數建議

```python
# 期貨（高槓桿）
backtest_signals(
    df,
    initial_capital=100_000,
    fee_rate=0.0004,      # Binance VIP0 期貨 Maker
    slippage_rate=0.001,
    leverage=5,
    stop_loss=0.03,
    take_profit=0.04,
    long_capital_ratio=0.9,
    max_hold_bars=72,     # 4h K 棒，約 12 天
)

# 現貨（保守）
backtest_signals(
    df,
    initial_capital=1_000_000,
    fee_rate=0.001,
    slippage_rate=0.002,
    leverage=1,
    stop_loss=0.08,
    take_profit=0.15,
    long_capital_ratio=0.95,
)
```

---

## 6. 新增自訂策略

### 6.1 策略模板

```python
# Technicalindicatorstrategy/my_strategy.py
from datetime import datetime
import pandas as pd
from ehutils.kline import get_binance_kline


def get_signals(
    symbol: str,
    interval: str,
    end_time: datetime,
    limit: int = 300,
    my_param: int = 20,   # ← 可調參數
) -> pd.DataFrame:
    # 1. 取得 K 線資料
    df = get_binance_kline(symbol, interval, end_time, limit)

    # 2. 計算指標
    df['my_indicator'] = df['close'].rolling(my_param).mean()

    # 3. 生成訊號
    df['signal'] = 0
    df['position'] = 0

    for i in range(1, len(df)):
        # 做多條件
        if df['close'].iloc[i] > df['my_indicator'].iloc[i]:
            df.loc[df.index[i], 'signal'] = 1
        # 做空條件
        elif df['close'].iloc[i] < df['my_indicator'].iloc[i]:
            df.loc[df.index[i], 'signal'] = -1

    # 4. 計算持倉狀態（position 追蹤）
    current_position = 0
    for i in range(len(df)):
        sig = df['signal'].iloc[i]
        if sig == 1:
            current_position = 1
        elif sig == -1:
            current_position = -1
        df.loc[df.index[i], 'position'] = current_position

    return df[['timestamp', 'open', 'high', 'low', 'close', 'signal', 'position']]
```

### 6.2 驗證策略

```python
from datetime import datetime
from Technicalindicatorstrategy.my_strategy import get_signals

df = get_signals("BTCUSDT", "4h", datetime.now(), limit=300)
assert set(['timestamp', 'open', 'high', 'low', 'close', 'signal', 'position']).issubset(df.columns)
assert df['signal'].isin([-1, 0, 1]).all()
assert df['position'].isin([-1, 0, 1]).all()
print("策略格式驗證通過")
print(df[['timestamp', 'signal', 'position']].tail(10))
```

---

## 7. 實盤部署檢查清單

部署前務必逐項確認：

- [ ] 以最近 6 個月數據回測，Sharpe > 1.0
- [ ] 最大回撤 < -20%，Profit Factor > 1.5
- [ ] Binance 測試網正常運行 5 個交易日以上
- [ ] API Key 僅開啟「讀取 + 交易」，未開啟提領
- [ ] `.env` 中 `TESTNET=False` 前再三確認
- [ ] 起始倉位不超過可承受損失的 20%
- [ ] 設定 Telegram 推播，確認訊號正常接收
- [ ] 確認伺服器時間與 UTC 同步（使用 `ntpd` 或雲端機器）

---

## 8. 常見問題

**Q：K 線數量不足，指標計算出 NaN？**  
A：增大 `limit` 參數。EMA(676) 需要至少 700+ 根 K 棒。

**Q：回測勝率高但實盤虧損？**  
A：常見原因：1. `slippage_rate` 設太低；2. 存在未來函數（看 FVG 策略的 `shift(1)`）；3. 訓練集過擬合，使用 Walk-Forward 驗證。

**Q：Optuna 優化結果每次不同？**  
A：正常，隨機採樣所致。設定 `sampler = optuna.samplers.TPESampler(seed=42)` 以重現結果。

**Q：Binance API 429 Rate Limit 錯誤？**  
A：優化時每次 trial 都呼叫 API，建議在策略內快取 K 線資料，而非每次重新抓取。

**Q：期貨部署時槓桿設定失敗？**  
A：Binance 同一幣種僅允許一個槓桿設定，確認沒有其他程式同時修改同一 symbol 的槓桿。
