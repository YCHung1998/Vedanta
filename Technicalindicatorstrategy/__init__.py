
REQUIRED_SIGNAL_COLS = ['timestamp', 'open', 'high', 'low', 'close', 'signal', 'position']

def validate_signals(df) -> None:
    """
    驗證策略輸出 DataFrame 格式正確性。
    在 backtest_signals() 呼叫前執行，提早發現格式錯誤。
    """
    import pandas as pd
    missing = [c for c in REQUIRED_SIGNAL_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"策略輸出缺少必要欄位：{missing}")
    if not df['signal'].isin([-1, 0, 1]).all():
        raise ValueError("signal 欄位值域必須為 {-1, 0, 1}，請檢查策略邏輯")
    if not df['position'].isin([-1, 0, 1]).all():
        raise ValueError("position 欄位值域必須為 {-1, 0, 1}，請檢查策略邏輯")
