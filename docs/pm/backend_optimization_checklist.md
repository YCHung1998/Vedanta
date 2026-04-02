# 後端成員優化 Checklist

> **文件版本：** v1.0 | **更新日期：** 2026-04-02  
> **對象：** 後端工程師 / 量化工程師  
> **目的：** 系統性改善 Vedanta 框架的計算效能、正確性、穩定性與可觀測性

---

## 使用說明

- 每個項目完成後打勾 `[x]`，並在備註欄填寫 PR 連結或 commit hash
- 標記 **[P0]** 的項目必須在上線前完成；**[P1]** 為 Phase 2 強烈建議；**[P2]** 為長期改善
- 每個大類完成後，需由另一位工程師 Code Review 確認

---

## 一、計算效能

### 1.1 K 線資料快取

- [ ] **[P1]** K 線資料 LRU 快取：相同幣種、時間週期、起訖時間的請求不重複呼叫 Binance API
  - 實作建議：使用 `functools.lru_cache` 或自訂 `dict` + TTL 機制
  - 快取 key：`(symbol, interval, since, limit)` 的 tuple
  - TTL：已完成的歷史 K 線永久快取；最新 K 線 TTL = interval 時間長度
  - 備註：___

- [ ] **[P1]** K 線分頁抓取：支援一次取得 > 1000 根 K 線（Binance API 單次上限 1000）
  - 實作建議：迴圈呼叫 `fetch_ohlcv()` 並以 `since` 參數分頁，直到取完所需時間範圍
  - 目標：能取得任意長度的歷史資料（如 3 年 4h K 線 = ~6570 根）
  - 備註：___

### 1.2 指標計算向量化

- [ ] **[P0]** 禁止 Python for-loop 逐行計算技術指標
  - 驗證方式：搜尋所有 `Technicalindicatorstrategy/*.py`，確認無 `for i in range(len(df)):` 形式的指標計算
  - 正確做法：使用 `pandas`/`numpy` 向量運算或 `ta`/`pandas_ta` 函式庫
  - 目標：每個策略的訊號計算時間 < 50ms（以 3000 根 K 線為基準）
  - 備註：___

- [ ] **[P1]** 回測引擎效能 profiling
  - 實作建議：加入 `cProfile` 或 `line_profiler` 量測 `backtest_signals()` 瓶頸
  - 目標：單次 trial 執行時間 < 50ms
  - 基準測試：固定 BTC/USDT 4h 1000 根 K 線跑 100 次取平均
  - 備註：___

### 1.3 Optuna 並行優化

- [ ] **[P1]** Optuna 優化啟用 `n_jobs=-1`（多核並行）
  - 修改位置：所有使用 `optuna.create_study().optimize()` 的腳本（如 `run_fvg_rsi_optimization.py`）
  - 注意：多核模式下需確認 `objective` 函式是 thread-safe（無共享可變狀態）
  - 目標：1000 次 trial 的優化時間縮短 50% 以上
  - 備註：___

- [ ] **[P2]** Optuna 支援分散式優化（多機器共用同一 storage）
  - 實作建議：使用 `optuna.storages.RDBStorage`（PostgreSQL/SQLite）作為共享 storage
  - 備註：___

---

## 二、正確性

### 2.1 Look-Ahead Bias 防止

- [ ] **[P0]** 所有策略訊號確認無 look-ahead bias
  - 驗證方式：確認每個策略的 `signal` 欄位在進入回測前已執行 `signal.shift(1)`（或等效邏輯），使訊號在「下一根 K 棒」才生效
  - 高風險函式：任何在計算訊號時引用了 `df['close'].iloc[i+1]` 或 `df['high'][i+1]` 的寫法
  - 影響檔案：`Technicalindicatorstrategy/` 底下所有策略
  - 備註：___

### 2.2 回測引擎正確性

- [ ] **[P0]** `equity_curve` 長度 == 輸入 DataFrame 長度
  - 驗證方式：在 `backtest_signals()` 末段加入 `assert len(equity_curve) == len(df), f"Length mismatch: {len(equity_curve)} vs {len(df)}"`
  - 目前程式碼位置：`Backtest/backtest.py` 第 319–322 行有補齊邏輯，但需確認補齊後仍正確對應時間序列
  - 備註：___

- [ ] **[P0]** 強平邏輯單元測試
  - 測試場景：已知槓桿 10x、入場價 $100、`maintenance_margin_ratio=0.005`，當價格跌至 $89.55 時應強平
  - 測試方法：構造含已知資料的 DataFrame，呼叫 `backtest_signals()`，確認 `exit_reason='Liquidated'` 在正確 K 棒觸發
  - 目標覆蓋率：強平邏輯分支測試覆蓋率 > 90%
  - 備註：___

- [ ] **[P0]** Sharpe Ratio 計算驗證
  - 驗證方式：取一段已知 equity curve，同步以 `scipy.stats` 手算年化 Sharpe，與 `backtest_signals()` 輸出比對，誤差 < 0.01
  - 重點確認：`periods_per_year` 在不同 interval（1h/4h/1d）下的計算是否正確
  - 備註：___

- [ ] **[P1]** 最壞情況 SL/TP 邏輯驗證
  - 情境：同一根 K 棒內 `high >= take_profit` 且 `low <= stop_loss` 同時成立時，應優先觸發 Stop Loss
  - 驗證方式：構造此類 K 棒資料，確認 `exit_reason='Stop Loss (Worst Case)'`
  - 備註：___

### 2.3 訊號驗證

- [ ] **[P1]** 所有策略輸出呼叫 `validate_signals()` 進行格式驗證
  - 函式設計建議：
    ```python
    def validate_signals(df: pd.DataFrame) -> bool:
        """驗證策略輸出 DataFrame 格式正確性"""
        assert 'signal' in df.columns, "缺少 signal 欄位"
        assert 'position' in df.columns, "缺少 position 欄位"
        assert df['signal'].isin([-1, 0, 1]).all(), "signal 值必須為 -1/0/1"
        assert df['position'].isin([-1, 0, 1]).all(), "position 值必須為 -1/0/1"
        assert not df['signal'].isna().any(), "signal 不可含 NaN"
        return True
    ```
  - 備註：___

---

## 三、穩定性

### 3.1 執行緒安全

- [ ] **[P0]** 所有 ThreadPool 有 `try-except`
  - 檢查位置：`online/auto_trade.py`、`online/auto_trade_future.py`、`online/auto_trade_future_dev.py` 中所有 `ThreadPoolExecutor` 或 `threading.Thread` 使用處
  - 修改方式：在 worker 函式頂層加入 `try-except Exception as e: logger.error(f"Thread error: {e}", exc_info=True)`
  - 備註：___

- [ ] **[P0]** MPOA 快取加 Thread Lock
  - 問題描述：多目標優化並行時，共享快取（如已計算的 trial 結果）可能發生 race condition
  - 修改方式：使用 `threading.Lock()` 包覆快取的讀寫操作
  - 備註：___

### 3.2 API 重試機制

- [ ] **[P0]** 所有 Binance API 呼叫有 retry（指數退避，最多 3 次）
  - 適用函式：`fetch_ohlcv()`、`place_order()`、`fetch_balance()`、`fetch_positions()`、`set_leverage()` 等
  - 實作建議：使用 `tenacity` 函式庫或手動實作：
    ```python
    import time
    def call_with_retry(fn, max_retries=3):
        for attempt in range(max_retries):
            try:
                return fn()
            except Exception as e:
                if attempt == max_retries - 1:
                    raise
                wait = 2 ** attempt  # 1s, 2s, 4s
                time.sleep(wait)
    ```
  - 備註：___

### 3.3 訂單成交確認

- [ ] **[P0]** `place_order` 後驗證訂單狀態
  - 修改位置：所有呼叫 `client.create_order()` 或 CCXT 建立訂單的位置
  - 驗證邏輯：
    ```python
    order = client.create_order(...)
    # 等待最多 10 秒確認成交
    for _ in range(5):
        order_status = client.fetch_order(order['id'], symbol)
        if order_status['status'] in ['closed', 'filled']:
            break
        time.sleep(2)
    else:
        logger.error(f"訂單 {order['id']} 未在預期時間內成交")
    ```
  - 備註：___

### 3.4 資料品質保護

- [ ] **[P1]** K 線資料品質檢查：收到資料後確認無 NaN、無時間跳空（gap > 2 倍 interval）
  - 若發現資料品質問題，記錄 log 並跳過該 K 棒，不產生訊號
  - 備註：___

- [ ] **[P1]** 策略計算前確認 DataFrame 長度 > 最大回看期（如 EMA 200 需至少 200 根 K 棒）
  - 備註：___

---

## 四、可觀測性

### 4.1 日誌標準化

- [ ] **[P0]** 統一使用 `logging` 模組，禁止 `print()`
  - 搜尋所有 `print(` 並替換為對應 log level：
    - 訂單資訊 → `logger.info()`
    - 警告/異常 → `logger.warning()` / `logger.error()`
    - 偵錯資訊 → `logger.debug()`
  - 影響範圍：`online/auto_trade_future.py` 目前有大量 `print()` 呼叫需替換
  - 備註：___

- [ ] **[P0]** 每次進出場記錄包含以下欄位：
  - `timestamp`（UTC ISO 8601 格式）
  - `symbol`（幣種，如 `BTC/USDT:USDT`）
  - `direction`（`long` / `short`）
  - `action`（`open` / `close`）
  - `price`（成交價）
  - `quantity`（倉位數量）
  - `position_size_usdt`（倉位 USDT 價值）
  - `reason`（訊號觸發原因，如 `Signal Change` / `Stop Loss`）
  - 備註：___

### 4.2 回測報告輸出

- [ ] **[P1]** 回測完成後自動輸出 JSON 報告檔案
  - 報告內容：所有績效指標（Sharpe/Sortino/Calmar/MDD/Profit Factor/Win Rate）+ 完整 trades_log
  - 輸出路徑：`回測紀錄/{strategy_name}_{symbol}_{interval}_{timestamp}.json`
  - 實作建議：在 `backtest_signals()` 傳回值中加入 `save_report(result, path)` 輔助函式
  - 備註：___

### 4.3 Telegram 推播標準格式

- [ ] **[P1]** Telegram 推播訊息包含以下必要欄位：
  - 策略名稱（如 `Vegas Channel`）
  - 幣種與時間框架（如 `BTC/USDT 4H`）
  - 訊號類型（`開多` / `開空` / `平倉`）
  - 進場價格
  - 預期止損價（SL）
  - 預期止盈價（TP）
  - 時間戳（UTC+8 台北時間，格式：`2026-04-02 14:30`）
  - 範例訊息格式：
    ```
    [Vegas Channel] BTC/USDT 4H
    訊號：開多
    進場價：$85,000
    止損：$83,300 (-2.0%)
    止盈：$89,250 (+5.0%)
    時間：2026-04-02 14:30 (UTC+8)
    ```
  - 備註：___

### 4.4 監控指標暴露

- [ ] **[P2]** 暴露關鍵運行指標供外部監控工具（如 Prometheus/Grafana 或 UptimeRobot）：
  - API 呼叫成功率
  - 訊號到下單延遲
  - 當前持倉數與持倉方向
  - 當日累計 P&L
  - 備註：___

---

## 五、程式品質

### 5.1 Magic Number 消除

- [ ] **[P1]** 所有策略參數消除 Magic Number，改為函式參數並設預設值
  - 高風險範例：在策略函式內直接寫 `ema_period = 200`、`rsi_threshold = 70` 等
  - 正確做法：改為 `def strategy(df, ema_period=200, rsi_threshold=70):`
  - 影響範圍：`Technicalindicatorstrategy/` 底下所有策略
  - 備註：___

- [ ] **[P1]** 硬編碼時區改為參數
  - 問題：部分程式可能硬編碼 `UTC+8` 或特定時區字串
  - 正確做法：改為傳入 `tz='Asia/Taipei'` 參數
  - 備註：___

### 5.2 文件與可讀性

- [ ] **[P1]** 關鍵函式有完整 docstring（包含 Args/Returns/Example）
  - 優先補充：`backtest_signals()`（已有部分）、所有策略的主函式、`auto_trade_future.py` 中的訂單函式
  - 格式標準：Google Style Docstring
  - 範例：
    ```python
    def backtest_signals(df, initial_capital=1000000, fee_rate=0.001, ...):
        """
        模擬交易策略並計算績效指標。

        Args:
            df (pd.DataFrame): 包含 ['open', 'high', 'low', 'close', 'signal', 'timestamp', 'position'] 的 DataFrame
            initial_capital (float): 初始資金，預設 1,000,000 USDT
            fee_rate (float): 交易手續費率（如 0.001 = 0.1%）
            ...

        Returns:
            dict: 包含 'Overview performance'、'Risk/performance ratios'、'trades_log'、'fig' 等鍵值

        Example:
            >>> result = backtest_signals(df, initial_capital=100000, fee_rate=0.001)
            >>> print(result['Risk/performance ratios']['Sharpe Ratio'])
        """
    ```
  - 備註：___

- [ ] **[P2]** 加入 Type Hints 到所有公開函式簽名
  - 備註：___

### 5.3 測試覆蓋率

- [ ] **[P1]** 建立單元測試框架（`pytest`）
  - 測試目錄：`tests/`
  - 最低要求測試項目：
    - `test_backtest.py`：強平邏輯、Sharpe 計算、equity_curve 長度
    - `test_strategies.py`：各策略 signal 輸出格式驗證（值域、無 NaN）
    - `test_auto_trade.py`：API 重試邏輯 mock 測試
  - 目標覆蓋率：核心模組 > 80%
  - 備註：___

- [ ] **[P2]** 加入 GitHub Actions CI，PR 合併前自動執行測試
  - 備註：___

---

## 完成確認簽核

| 類別 | 完成日期 | 負責人 | Reviewer | 備註 |
|-----|---------|-------|---------|-----|
| 計算效能 | | | | |
| 正確性 | | | | |
| 穩定性 | | | | |
| 可觀測性 | | | | |
| 程式品質 | | | | |

---

## 附錄：快速參考

### P0 項目清單（上線前必須完成）

- [ ] 1.2 禁止 for-loop 計算指標
- [ ] 2.1 Look-Ahead Bias 驗證
- [ ] 2.2 equity_curve 長度一致
- [ ] 2.2 強平邏輯單元測試
- [ ] 2.2 Sharpe Ratio 計算驗證
- [ ] 3.1 ThreadPool try-except
- [ ] 3.1 MPOA 快取 Lock
- [ ] 3.2 API 呼叫 retry 機制
- [ ] 3.3 訂單成交確認
- [ ] 4.1 logging 模組（禁止 print）
- [ ] 4.1 每次進出場完整記錄

### 常用驗證指令

```bash
# 搜尋所有 print() 呼叫
grep -rn "print(" online/ Technicalindicatorstrategy/ --include="*.py"

# 搜尋可能的 for-loop 指標計算
grep -rn "for i in range(len(df))" Technicalindicatorstrategy/ --include="*.py"

# 搜尋 Magic Number（直接賦值的數字）
grep -rn "= [0-9]\+\b" Technicalindicatorstrategy/ --include="*.py" | grep -v "def \|#\|docstring"

# 執行測試
uv run pytest tests/ -v --cov=Backtest --cov=online --cov=Technicalindicatorstrategy
```

---

*本 Checklist 應定期更新，反映框架最新架構與發現的問題。*
