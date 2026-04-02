# PM 文件索引

> **最後更新：** 2026-04-02 | **維護人：** Product Team

本目錄為 Vedanta 量化交易框架的產品管理文件，涵蓋產品規劃、上線驗證流程與後端優化指引。

---

## 文件清單

| 文件 | 對象 | 說明 |
|-----|-----|-----|
| [roadmap.md](./roadmap.md) | 全體成員 | 產品 Roadmap，分 4 個 Phase 規劃從穩定性修復到平台化的演進路線，含量化成功門檻 |
| [live_trading_checklist.md](./live_trading_checklist.md) | 交易者 / 風控 | 假實際開單（測試網）全流程 Checklist，分 5 個階段，每項含驗證方式，上線前必須 100% 完成 |
| [backend_optimization_checklist.md](./backend_optimization_checklist.md) | 後端 / 量化工程師 | 後端技術優化 Checklist，涵蓋計算效能、正確性、穩定性、可觀測性、程式品質共 5 大類 |

---

## 快速導覽

### 我是交易者，想要上線一個新策略
1. 確認策略回測完成
2. 依序執行 [live_trading_checklist.md](./live_trading_checklist.md) 全部 5 個階段
3. 階段 1 未通過 → 回到策略優化
4. 階段 3 未通過 → 修復問題後重新計時 5 天

### 我是後端工程師，想知道需要做什麼優化
1. 開啟 [backend_optimization_checklist.md](./backend_optimization_checklist.md)
2. 優先處理標記 **[P0]** 的項目（上線前必須完成）
3. 每個項目完成後在 GitHub Issue 或 PR 中標記對應編號

### 我是 PM，想了解產品方向
1. 開啟 [roadmap.md](./roadmap.md)
2. 查看當前所處 Phase 的完成狀態
3. 每季度與團隊重新評估優先順序

---

## 專案概況

**Vedanta** 是一套加密貨幣量化交易框架，主要能力：

- **35+ 技術指標策略**（ADX, Bollinger Bands, CCI, EMA, MACD, RSI, Vegas Channel, Turtle, FVG, Smart Money 等）
- **歷史回測引擎**（Sharpe / Sortino / Calmar / MDD / Profit Factor）
- **Optuna 多目標參數優化**（TPE + NSGA-II，支援多核並行）
- **Binance 期貨/現貨自動交易**（含 SL/TP 掛單，透過 CCXT）
- **Telegram 訊號推播**

---

## 相關檔案入口

| 用途 | 檔案 |
|-----|-----|
| 回測使用範例 | `backtest_usage.ipynb` |
| 上線交易範例 | `online_usage.ipynb` / `turtle_run.py` |
| 策略優化範例 | `TurtleMACDTimeZoneFilter_optimization_usage.ipynb` |
| 回測引擎核心 | `Backtest/backtest.py` |
| 期貨自動交易 | `online/auto_trade_future.py` |
| 策略目錄 | `Technicalindicatorstrategy/` |
