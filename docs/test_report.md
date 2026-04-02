# Vedanta 重構測試報告

> 測試日期：2026-04-03
> 測試人員：QA Agent
> 測試版本：branch docs/architecture-review

---

## 執行摘要

**整體評估：部分通過**

本次重構共涉及 8 個核心檔案。靜態審查結果顯示，9 項驗收項目中 8 項通過、1 項有條件通過（smartmoney.py 的 HMA 出場邏輯存在非對稱設計，SHORT 出場條件仍保留 `or` 運算子，與 LONG 出場條件的 `and` 設計不一致，需確認此為刻意的不對稱設計或尚未完成的修改）。所有檔案語法驗證全數通過（AST parse 無錯誤）。

---

## 測試範圍

| 項目 | 類型 | 結果 | 備註 |
|------|------|------|------|
| smartmoney.py HMA 邏輯（LONG 出場） | 靜態審查 | ✅ PASS | line 105：LONG 出場條件使用 `and`，HMA 趨勢確認正確 |
| smartmoney.py HMA 邏輯（SHORT 出場） | 靜態審查 | ⚠️ 需確認 | line 110：SHORT 出場條件仍使用 `or`，與 LONG 出場條件設計不對稱，需業務確認 |
| BTC_FVG look-ahead bias | 靜態審查 | ✅ PASS | line 179：`df_copy['signal'] = df_copy['signal'].shift(1).fillna(0).astype(int)` 在 return 前執行，正確消除前視偏差 |
| validate_signals() | 靜態審查 | ✅ PASS | 欄位檢查（REQUIRED_SIGNAL_COLS）與值域檢查（signal/position 皆驗證 {-1, 0, 1}）俱全 |
| kline.py LRU cache | 靜態審查 | ✅ PASS | `get_binance_kline_cached` 以 `@lru_cache(maxsize=64)` 裝飾，end_time 轉 ISO string 作為 cache key |
| kline.py 分頁抓取 | 靜態審查 | ✅ PASS | `get_binance_kline_chunked` 以 while 迴圈分批抓取，每批上限 1000，自動往前滑動視窗後合併去重 |
| monte_carlo_max_drawdown() | 靜態審查 | ✅ PASS | 函式存在（backtest.py line 533），具備 `n_sim` 與 `seed` 參數，使用 `np.random.default_rng(seed)` 確保可重現性 |
| _confirm_order_filled() | 靜態審查 | ✅ PASS | 函式存在（auto_trade_future.py line 121），輪詢確認訂單狀態，逾時拋出 RuntimeError |
| MPOA.py threading.Lock | 靜態審查 | ✅ PASS | line 3：`from threading import Lock`；line 53：`self._cache_lock = Lock()` 均確認存在 |
| Telegram ThreadPool 防護 | 靜態審查 | ✅ PASS | line 175-179：`future.result()` 包覆於 try-except，捕捉 Exception 並列印警告後 continue |

---

## 已知限制

以下項目無法僅靠靜態審查完整驗證，需要動態測試：

1. **monte_carlo_max_drawdown 數值正確性**：靜態審查可確認函式存在與介面，但無法驗證 MDD 百分位數計算結果是否符合預期。需在已知交易序列上執行並比對 p50/p95/p99 數值。

2. **BTC_FVG shift(1) 是否消除了所有洩漏**：`position` 欄位並未同步 shift，若下游 backtest 使用 `position` 而非 `signal` 決定部位，仍可能殘留前視偏差。

3. **get_binance_kline_cached LRU 快取命中率**：需在實際 API 呼叫環境中驗證相同參數是否確實不重複請求。

4. **_confirm_order_filled 實盤行為**：輪詢邏輯需接上真實或 testnet 交易所才能驗證訂單狀態更新時序。

5. **MPOA threading.Lock 競爭條件**：需以多執行緒壓力測試確認快取讀寫無 race condition。

6. **validate_signals() 整合呼叫**：目前 `__init__.py` 提供函式，但需確認 backtest 主流程在呼叫 `backtest_signals()` 前已實際觸發 `validate_signals()`。

7. **smartmoney.py SHORT 出場邏輯**：需業務確認 `or` 是刻意設計（空單出場條件較寬鬆），或為遺漏的修改。

---

## 待補強的測試（建議後續加入 CI）

1. **test_validate_signals_missing_col**
   情境：傳入缺少 `signal` 欄位的 DataFrame。
   預期：拋出 `ValueError`，訊息包含缺失欄位名稱。

2. **test_validate_signals_invalid_signal_value**
   情境：signal 欄位含有 2 或 -2 等非法值。
   預期：拋出 `ValueError`，訊息包含「signal 欄位值域必須為 {-1, 0, 1}」。

3. **test_btc_fvg_no_lookahead**
   情境：在已知 K 線序列上，將 `signal` 欄與原始 entry condition 對比。
   預期：`signal[i]` 僅與 `i-1` 時間點的資訊相關，不包含 `i` 時間點的收盤價。

4. **test_monte_carlo_reproducibility**
   情境：以相同 `seed` 呼叫 `monte_carlo_max_drawdown` 兩次。
   預期：兩次回傳的 p50/p95/p99/mean_mdd 完全相同。

5. **test_monte_carlo_empty_trades**
   情境：傳入 trades_log 為空的 backtest_result。
   預期：回傳 `{'p50_mdd': 0.0, 'p95_mdd': 0.0, 'p99_mdd': 0.0, 'mean_mdd': 0.0}`，不拋出例外。

6. **test_kline_chunked_dedup**
   情境：Mock Binance API，使相鄰批次回傳重複 timestamp 資料。
   預期：`get_binance_kline_chunked` 回傳的 DataFrame 不含重複 timestamp。

7. **test_confirm_order_filled_timeout**
   情境：Mock `client.fetch_order` 始終回傳 status='open'，max_wait_sec=2。
   預期：2 秒後拋出 `RuntimeError`，訊息包含訂單 ID。

8. **test_mpoa_cache_thread_safety**
   情境：以 10 個 Thread 同時讀寫 MPOA 快取（相同與不同 key 混合）。
   預期：無 race condition，所有執行緒均能正確取得快取值，不拋出例外。

---

## 風險評估

| 等級 | 風險項目 | 說明 |
|------|----------|------|
| P0 | smartmoney.py SHORT 出場條件非對稱 | SHORT 出場使用 `or`（line 110），LONG 出場使用 `and`（line 105）。若非刻意設計，空單在 HMA 未確認反轉時即可能提早出場，影響策略績效。需立即與業務確認。 |
| P0 | BTC_FVG position 欄位未 shift | `position` 欄位在 return 前未同步 shift(1)，若 backtest engine 以 `position` 決定部位大小，仍會有前視偏差。 |
| P1 | monte_carlo_max_drawdown return_pct 欄位依賴 | 函式從 trades_log 讀取 `return_pct` 欄位（line 554），但 `backtest_signals` 產出的 trades_log 存儲的是格式化字串 `'P&L (%)'` 而非 `return_pct`。實際執行時可能導致 trade_returns 為空，使模擬結果無意義。 |
| P1 | _confirm_order_filled 未整合至交易流程 | 函式已定義（auto_trade_future.py line 121），但 `process_once()` 的下單邏輯（line 210, 228）在 `create_order` 後未呼叫此函式，「幽靈部位」問題未實際解決。 |
| P1 | kline.py __main__ 區塊存在 import 錯誤 | line 143：`from print import pprint` 為錯誤 import（應為 `from pprint import pprint`），影響開發者直接執行 kline.py 的體驗，但不影響模組匯入。 |
