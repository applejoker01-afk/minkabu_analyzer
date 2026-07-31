"""
core/portfolio_backtest.py を使って、複数銘柄同時保有を想定したポートフォリオ単位の
バックテストを実行するCLIスクリプト。単体シグナルの勝率(run_signal_backtest.py)や
exitルール別の成績(run_exit_backtest.py)とは別に、「実際に運用したら資産曲線・
最大ドローダウン・シャープレシオはどうなるか」を検証する。

使い方:
    python run_portfolio_backtest.py --market jp_prime --limit 150 --period 3y --capital 1000000 --max-positions 10
"""

import argparse

from core.portfolio_backtest import collect_trades_over_universe, simulate_portfolio, compute_benchmark_return
from core.universe import get_universe

parser = argparse.ArgumentParser(description="ポートフォリオ単位のバックテスト(複数銘柄同時保有・資金管理あり)")
parser.add_argument("--market", default="jp_prime", choices=["jp_prime", "jp_standard", "jp_growth", "jp_all", "sp500"])
parser.add_argument("--limit", type=int, default=150, help="対象銘柄数(既定: 150)")
parser.add_argument("--period", default="3y", help="検証期間(既定: 3y)")
parser.add_argument("--capital", type=float, default=1_000_000.0, help="初期資金(円、既定: 100万円)")
parser.add_argument("--max-positions", type=int, default=10, help="同時保有できる建玉数の上限(既定: 10)")
args = parser.parse_args()

print(f"ユニバース '{args.market}' からトレードを収集します(最大{args.limit}銘柄)...", flush=True)
tickers = get_universe(args.market, limit=args.limit)

trades = collect_trades_over_universe(tickers, period=args.period)
print(f"\n収集トレード数: {len(trades)}件", flush=True)

if not trades:
    print("トレードが1件も収集できませんでした。終了します。", flush=True)
    raise SystemExit(1)

result = simulate_portfolio(trades, initial_capital=args.capital, max_concurrent_positions=args.max_positions)
benchmark = compute_benchmark_return(period=args.period)

print("\n==================================================")
print("【ポートフォリオ・バックテスト結果】")
print("==================================================")
print(f"初期資金: {result.initial_capital:,.0f}円")
print(f"最終資金: {result.final_capital:,.0f}円")
print(f"トータルリターン: {result.total_return_pct:+.2f}%")
print(f"最大ドローダウン: -{result.max_drawdown_pct:.2f}%")
print(f"シャープレシオ(簡易・トレード単位): {result.sharpe_ratio}")
print(f"実行トレード数: {result.n_trades_executed}件 / 建玉上限超過で見送り: {result.n_trades_skipped}件")
print(f"ポートフォリオ勝率: {result.win_rate_pct}%")
if benchmark is not None:
    print(f"\n比較: 同期間TOPIX連動ETF(1306.T)買い持ちのリターン: {benchmark:+.2f}%")
    diff = result.total_return_pct - benchmark
    print(f"ベンチマーク対比: {diff:+.2f}pt")
print("==================================================\n")

print(
    "注意: このバックテストは均等額・非複利のポジションサイジング、実現ベースの資産曲線"
    "(日次時価評価なし)という簡略化を含みます。詳細はcore/portfolio_backtest.pyのdocstring参照。",
    flush=True,
)
