import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data.fetcher import fetch_stock_data
from core.rsi import add_full_rsi_metrics
from core.backtest import RSIBacktester

def main():
    print("=== データ取得テスト: トヨタ自動車 (7203.T) ===")
    df = fetch_stock_data("7203.T", period="1y")
    print(f"取得行数: {len(df)}")
    
    if df.empty:
        print("エラー: データの取得に失敗しました")
        return

    print("\n=== RSI & ダイバージェンス計算テスト ===")
    rsi_df = add_full_rsi_metrics(df, period=14, method="wilder")
    print(rsi_df[['Close', 'RSI', 'RSI_Signal', 'Bullish_Divergence', 'Bearish_Divergence']].tail(10))
    
    bull_count = rsi_df['Bullish_Divergence'].sum()
    bear_count = rsi_df['Bearish_Divergence'].sum()
    print(f"強気ダイバージェンス検出数: {bull_count}, 弱気ダイバージェンス検出数: {bear_count}")

    print("\n=== RSI バックテスト実行テスト ===")
    backtester = RSIBacktester()
    res = backtester.run_backtest(df, rsi_period=14, buy_threshold=35, sell_threshold=65, strategy_type="oversold_overbought")
    print(f"トータルリターン: {res['total_return_pct']}%")
    print(f"勝率: {res['win_rate_pct']}%")
    print(f"プロフィットファクター: {res['profit_factor']}")
    print(f"最大ドローダウン: {res['max_drawdown_pct']}%")
    print(f"総トレード数: {res['total_trades']}")

if __name__ == "__main__":
    main()
