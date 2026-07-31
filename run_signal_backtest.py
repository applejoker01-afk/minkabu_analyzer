"""
core/signal_backtest.py を使って、テクニカル系【極致的シグナル】の過去勝率を検証し、
data_cache/signal_backtest_stats.json に保存するCLIスクリプト。

generate_report.py はこの統計ファイルがあれば、シグナルに検証済み勝率を付記する。
実行時間がかかる(1銘柄あたり3年分のヒストリカルデータをダウンロード)ため、
全銘柄ではなく --limit で絞ったサンプルで実行することを推奨する。
週1回程度の頻度で再実行すれば十分(相場環境が数日で大きく変わるものではないため)。

使い方:
    python run_signal_backtest.py --market jp_prime --limit 150 --period 3y
"""

import argparse

from core.signal_backtest import HORIZONS, HORIZON_LABELS, run_backtest_over_universe, save_stats
from core.universe import get_universe

parser = argparse.ArgumentParser(description="テクニカル系【極致的シグナル】の過去勝率をバックテスト検証する")
parser.add_argument("--market", default="jp_prime", choices=["jp_prime", "jp_standard", "jp_growth", "jp_all", "sp500"])
parser.add_argument("--limit", type=int, default=150, help="サンプルとする銘柄数上限 (既定: 150)")
parser.add_argument("--period", default="3y", help="遡る期間 (yfinance形式、既定: 3y)")
args = parser.parse_args()

print(f"ユニバース '{args.market}' から最大{args.limit}銘柄を取得中...", flush=True)
tickers = get_universe(args.market, limit=args.limit)
print(f"{len(tickers)}銘柄でバックテストを開始します(期間: {args.period})。数十分かかる場合があります。\n", flush=True)

stats = run_backtest_over_universe(tickers, period=args.period)

if not stats:
    print("\n有効なシグナルイベントが検出できませんでした。統計ファイルは更新しません。")
else:
    save_stats(stats, sample_tickers=len(tickers))
    print(f"\n==================================================")
    print(f"シグナル種類別 勝率検証結果 (サンプル{len(tickers)}銘柄)")
    print(f"==================================================")
    for name, entry in stats.items():
        print(f"・{name} [{entry['direction']}]  n={entry['sample_size']}")
        horizons = entry.get("horizons", {})
        for h in HORIZONS:
            hs = horizons.get(str(h))
            if hs:
                label = HORIZON_LABELS.get(h, f"{h}営業日")
                print(f"    {label:<12} n={hs['n']:<6} 勝率={hs['win_rate_pct']:>5}%  平均リターン={hs['avg_return_pct']:>6}%")
        by_regime = entry.get("by_regime", {})
        gc = by_regime.get("golden_cross", {}).get("10")
        ngc = by_regime.get("non_golden_cross", {}).get("10")
        if gc:
            print(f"    └ ゴールデンクロス中(中期上昇トレンド・10日後): n={gc['n']}  勝率={gc['win_rate_pct']}%  平均リターン={gc['avg_return_pct']}%")
        if ngc:
            print(f"    └ ゴールデンクロス外(10日後): n={ngc['n']}  勝率={ngc['win_rate_pct']}%  平均リターン={ngc['avg_return_pct']}%")
        by_score = entry.get("by_confirm_score", {})
        for score in range(4):
            s = by_score.get(str(score), {}).get("10")
            if s:
                print(f"    └ 確度スコア{score}点(10日後): n={s['n']}  勝率={s['win_rate_pct']}%  平均リターン={s['avg_return_pct']}%")
    print(f"==================================================")
    print("data_cache/signal_backtest_stats.json に保存しました。")
