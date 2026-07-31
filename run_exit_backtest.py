"""
core/exit_backtest.py を使って、検証済みエントリーシグナル(押し目買い・モメンタム継続系)に対する
複数のexit(利確・損切り)ルールを比較するCLIスクリプト。

使い方:
    python run_exit_backtest.py --market jp_prime --limit 150 --period 3y
"""

import argparse

from core.exit_backtest import EXIT_RULES, aggregate_exit_stats, run_exit_backtest_over_universe, save_exit_stats
from core.universe import get_universe

EXIT_RULE_LABELS = {
    "atr_fixed": "ATR固定(現行ロジック: 損切りATR×1/利確ATR×1.5)",
    "trailing_atr": "トレーリングATR(最高値からATR×1下で決済)",
    "ma_dead_cross": "移動平均デッドクロス(5日<25日で決済)",
    "time_limit_20d": "20営業日で機械的に決済(比較用ベースライン)",
}

parser = argparse.ArgumentParser(description="エントリーシグナルに対するexitルールをバックテスト比較する")
parser.add_argument("--market", default="jp_prime", choices=["jp_prime", "jp_standard", "jp_growth", "jp_all", "sp500"])
parser.add_argument("--limit", type=int, default=150, help="サンプルとする銘柄数上限 (既定: 150)")
parser.add_argument("--period", default="3y", help="遡る期間 (yfinance形式、既定: 3y)")
args = parser.parse_args()

print(f"ユニバース '{args.market}' から最大{args.limit}銘柄を取得中...", flush=True)
tickers = get_universe(args.market, limit=args.limit)
print(f"{len(tickers)}銘柄でexitルールのバックテストを開始します(期間: {args.period})。\n", flush=True)

events = run_exit_backtest_over_universe(tickers, period=args.period)

if events.empty:
    print("\n有効なトレードイベントが検出できませんでした。")
else:
    stats = aggregate_exit_stats(events)
    save_exit_stats(stats, sample_tickers=len(tickers))

    print(f"\n==================================================")
    print(f"シグナル別 × exitルール別 バックテスト結果 (サンプル{len(tickers)}銘柄)")
    print(f"==================================================")
    for signal_name, rules in stats.items():
        print(f"\n・{signal_name}")
        for rule in EXIT_RULES:
            r = rules.get(rule)
            if not r:
                continue
            label = EXIT_RULE_LABELS.get(rule, rule)
            print(f"    {label}")
            print(f"        n={r['n']}  勝率={r['win_rate_pct']}%  平均リターン={r['avg_return_pct']}%  "
                  f"プロフィットファクター={r['profit_factor']}  平均保有={r['avg_days_held']}営業日")
    print(f"\n==================================================")
    print("data_cache/exit_backtest_stats.json に保存しました。")
