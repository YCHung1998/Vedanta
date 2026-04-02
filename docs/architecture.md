# Vedanta — 系統架構文件

> 目標讀者：後端工程師、量化研究員  
> 最後更新：2026-04-03

---

## 1. 系統定位

Vedanta 是一套**加密貨幣量化交易框架**，涵蓋從策略研究、歷史回測、參數優化到自動化實盤部署的完整生命週期。  
底層交易所對接使用 Binance REST API（透過 `ccxt` 抽象層），策略訊號格式統一，可插拔替換。

---

## 2. 整體資料流

```
┌─────────────────────────────────────────────────────────────────┐
│                     研究 / 回測 路徑                              │
│                                                                 │
│  Binance REST API                                               │
│       │                                                         │
│       ▼                                                         │
│  ehutils/kline.py          ← K 線數據抓取 + 格式化                │
│       │                                                         │
│       ▼                                                         │
│  Technicalindicatorstrategy/  ← 策略 Signal 生成                  │
│       │  DataFrame[timestamp, OHLCV, signal, position]          │
│       ▼                                                         │
│  Backtest/backtest.py      ← 回測引擎 (PnL / 風險指標)            │
│       │  Dict[metrics, equity_curve, trades_log, fig]           │
│       ▼                                                         │
│  Plot/plot.py              ← 視覺化（權益曲線、進出場圖、報酬分佈）  │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                     參數優化 路徑                                  │
│                                                                 │
│  Multi_parameter_optimization_analysis/MPOA.py                  │
│       │  Optuna Study (TPE / NSGA-II)                           │
│       │    └─ objective() → 呼叫 Backtest/backtest.py           │
│       ▼                                                         │
│  Pareto Front / Best Trial → 輸出最佳參數                         │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                     實盤 路徑                                     │
│                                                                 │
│  online/auto_trade_future.py  (期貨)                             │
│  online/auto_trade.py         (現貨)                             │
│       │  定時拉最新 K 線 → 執行策略 → 下單                          │
│       ▼                                                         │
│  Binance API (市價單 + SL/TP 掛單)                                │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. 模組職責表

| 路徑 | LOC | 核心職責 | 對外介面 |
|------|-----|---------|---------|
| `ehutils/kline.py` | 114 | K 線抓取、CCXT 封裝 | `get_binance_kline(symbol, interval, end_time, limit)` |
| `Technicalindicatorstrategy/*.py` | ~3,500 | 技術指標計算 + 訊號生成 | `get_signals(...) → DataFrame` |
| `Backtest/backtest.py` | 530 | 歷史回測引擎 | `backtest_signals(df, **params) → Dict` |
| `Plot/plot.py` | 246 | 結果視覺化 | `plot_backtest_result(result)` |
| `Multi_parameter_optimization_analysis/MPOA.py` | 1,342 | Optuna 多目標優化 | `FlexibleStrategyOptimizer(config).run_optimization(n_trials)` |
| `online/auto_trade_future.py` | 234 | 期貨自動交易 | `auto_trade_futures(symbol, interval, strategy, ...)` |
| `online/auto_trade.py` | 95 | 現貨自動交易 | `auto_trade(symbol, interval, strategy)` |
| `refactor_telegram_message_bot_vegas.py` | 209 | Telegram 訊號掃描推播 | `CryptoVegasScanner.run_scanner()` |

---

## 4. 策略介面規範

所有策略**必須**回傳含以下欄位的 DataFrame：

```python
# 必要欄位
Required = ['timestamp', 'open', 'high', 'low', 'close', 'signal', 'position']

# signal  值域：1 (做多進場), -1 (做空進場), 0 (無訊號)
# position 值域：1 (持多), -1 (持空), 0 (空倉)
```

**標準函式簽名**（參考 `testsma.py`）：

```python
def get_signals(
    symbol: str,          # e.g. "BTCUSDT"
    interval: str,        # e.g. "1h", "4h", "1d"
    end_time: datetime,   # 截止時間（用於回測滑動視窗）
    limit: int = 300,     # K 線數量
    **params              # 策略可調參數
) -> pd.DataFrame:
    ...
```

---

## 5. 回測引擎核心邏輯

```
初始資本
    │
    ├─ 每根 K 棒迭代
    │    ├─ 有持倉 → 檢查 SL / TP / 最大持倉 K 棒數 / 反向訊號
    │    │              → 觸發則平倉，計算 PnL 並更新 equity_curve
    │    └─ 空倉   → 有進場訊號則記錄 entry_price / entry_position
    │
    ├─ 強制清算邏輯
    │    equity + unrealized_pnl < maintenance_margin → 強制平倉
    │
    └─ 結果彙整
         ├─ 績效指標：Sharpe / Sortino / Calmar / Win Rate / Profit Factor
         ├─ 權益曲線
         └─ 交易日誌
```

**重要參數**：

| 參數 | 預設 | 說明 |
|------|------|------|
| `initial_capital` | 1,000,000 | 起始資金 (USDT) |
| `fee_rate` | 0.0005 | 單邊手續費 (0.05%) |
| `slippage_rate` | 0.001 | 最大滑價比例 |
| `leverage` | 1 | 槓桿倍數 |
| `long_capital_ratio` | 0.95 | 每次進場使用資金比例 |
| `stop_loss` | 0.05 | 停損比例 |
| `take_profit` | 0.1 | 停利比例 |
| `max_hold_bars` | 無限 | 最大持倉 K 棒數 |

---

## 6. 參數優化架構

```
FlexibleStrategyOptimizer
    │
    ├─ UniqueParamsSampler     ← 避免重複試驗的自訂 TPE Sampler
    │
    ├─ objective(trial)
    │    ├─ trial.suggest_*()  ← 從搜索空間採樣
    │    ├─ strategy.get_signals(...)
    │    ├─ backtest_signals(...)
    │    └─ 計算 composite_score
    │         = 0.4×Sharpe + 0.4×Sortino + 0.2×Calmar
    │
    └─ study.optimize(n_trials, n_jobs)
         ├─ 單目標：TPE Sampler → maximize composite_score
         └─ 多目標：NSGA-II → Pareto Front [Sharpe, Sortino]
```

---

## 7. 實盤部署架構

```
auto_trade_future.py
    │
    ├─ set_leverage(client, symbol, leverage)
    │
    └─ 主迴圈（while True, sleep=interval）
         ├─ strategy.get_signals(...)  ← 取最新 K 線訊號
         ├─ 查詢當前持倉
         │
         ├─ 若 signal == 1 (做多)
         │    ├─ 計算 ATR 倉位大小
         │    ├─ 市價開多
         │    └─ 掛 SL / TP 限價單
         │
         ├─ 若 signal == -1 (做空)
         │    └─ 同上（方向相反）
         │
         └─ 超過 max_hold_bars → 強制平倉
```

---

## 8. 策略清單

| 策略檔案 | 核心指標 | 適用場景 |
|---------|---------|---------|
| `sma.py` | SMA 交叉 | 趨勢追蹤（基準策略） |
| `ema.py` | EMA 交叉 | 趨勢追蹤（平滑版 SMA） |
| `macd.py` | MACD Histogram | 趨勢 + 動能 |
| `rsi.py` | RSI | 均值回歸 |
| `boll.py` | Bollinger Bands | 波動率 + 均值回歸 |
| `kd.py` | KD 隨機指標 | 超買超賣反轉 |
| `cci.py` | CCI | 超買超賣反轉 |
| `adx.py` | ADX | 趨勢強度過濾 |
| `williams.py` | Williams %R | 超買超賣 |
| `momentum.py` | Price Momentum | 動能追蹤 |
| `vegas.py` | EMA(144/169) 通道 | 趨勢突破 |
| `smartmoney.py` | Vegas + HMA | 法人資金流向 |
| `TurtleMACDTimeZoneFilter.py` | 海龜 + MACD + 時區過濾 | 突破 + 時段過濾 |
| `BTC_FVG.py` | FVG + RSI + EMA | 結構性缺口 |
| `fvg_rsi_strategy_optimized.py` | FVG + RSI (優化版) | 結構性缺口（調參後） |

---

## 9. 環境依賴

```
Python >= 3.10
ccxt >= 4.5.1          # 交易所 API 抽象
python-binance >= 1.0.29
ta >= 0.11.0           # 技術指標計算庫
optuna >= (MPOA deps)  # 超參數優化
google-generativeai >= 0.8.5  # Gemini AI（新聞情緒策略）
python-dotenv >= 1.1.1
pandas / numpy / matplotlib / seaborn
```

---

## 10. 目錄結構

```
Vedanta/
├── Backtest/                          # 回測引擎
├── online/                            # 實盤交易模組
├── Technicalindicatorstrategy/        # 35+ 策略實現
├── Plot/                              # 結果視覺化
├── ehutils/                           # 工具庫 (K 線抓取)
├── Multi_parameter_optimization_analysis/  # 參數優化框架
├── PINE/                              # TradingView Pine Script 對應版本
├── 回測紀錄/                           # 人工回測結果存檔
├── Research/                          # 研究草稿
├── docs/                              # ← 本文件資料夾
├── *.ipynb                            # 功能示範 Notebook
├── turtle_run.py / vegas_run.py       # 實盤入口腳本
├── .env-example                       # 環境變數範本
└── CLAUDE.md                          # AI 協作說明
```
