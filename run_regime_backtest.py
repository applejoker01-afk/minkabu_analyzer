"""
2024年8月の日本株急落(いわゆる「令和のブラックマンデー」、2024-08-05に日経平均が
最大ドローダウン-25.5%、円キャリー取引の巻き戻し・日銀利上げが引き金)の期間に絞って、
検証済みのエントリーシグナル・exitルールが実際にどう振る舞ったかを検証する。

これまでのcore/signal_backtest.py・core/exit_backtest.pyのバックテストは3年間を
プールした集計だったため、急落局面での成績が強気相場の成績に埋もれて見えなくなっていた。
このスクリプトはシグナル発生日を「急落期間」と「それ以外の期間」に分けて集計し直す。

急落期間の定義: 2024-07-11(直近高値圏)〜2024-09-30(その後の乱高下が落ち着くまで)。
根拠: 日経平均の期間中の最大ドローダウンは2024-08-05に-25.5%を記録。

使い方:
    python run_regime_backtest.py --market jp_prime --limit 100 --period 3y
"""

import argparse
from datetime import datetime

import pandas as pd

from core.exit_backtest import (
    EXIT_RULE_LABELS, EXIT_RULES, aggregate_exit_stats, backtest_ticker_exits,
)
from core.signal_backtest import HORIZONS, HORIZON_LABELS, aggregate_stats, backtest_ticker
from core.universe import get_universe

CRASH_START = pd.Timestamp("2024-07-11")
CRASH_END = pd.Timestamp("2024-09-30")

parser = argparse.ArgumentParser(description="2024年8月の日本株急落期間に絞ってシグナル・exitルールの成績を検証する")
parser.add_argument("--market", default="jp_prime", choices=["jp_prime", "jp_standard", "jp_growth", "jp_all", "sp500"])
parser.add_argument("--limit", type=int, default=100, help="サンプルとする銘柄数上限 (既定: 100)")
parser.add_argument("--period", default="3y", help="遡る期間 (急落期間を含む必要がある、既定: 3y)")
args = parser.parse_args()

print(f"ユニバース '{args.market}' から最大{args.limit}銘柄を取得中...", flush=True)
tickers = get_universe(args.market, limit=args.limit)
print(f"{len(tickers)}銘柄でレジーム別バックテストを開始します(急落期間: {CRASH_START.date()}〜{CRASH_END.date()})。\n", flush=True)

signal_events = []
exit_events = []
for i, (code, name) in enumerate(tickers, 1):
    print(f"[{i}/{len(tickers)}] 処理中: {code} {name}", flush=True)
    try:
        ev = backtest_ticker(code, period=args.period)
        if not ev.empty:
            signal_events.append(ev)
    except Exception as e:
        print(f"  -> シグナルバックテストをスキップ({e})", flush=True)
    try:
        ex = backtest_ticker_exits(code, period=args.period)
        if not ex.empty:
            exit_events.append(ex)
    except Exception as e:
        print(f"  -> exitバックテストをスキップ({e})", flush=True)

if not signal_events and not exit_events:
    print("\n有効なイベントが検出できませんでした。")
    raise SystemExit(0)

all_signal_events = pd.concat(signal_events, ignore_index=True) if signal_events else pd.DataFrame()
all_exit_events = pd.concat(exit_events, ignore_index=True) if exit_events else pd.DataFrame()

def in_crash(df: pd.DataFrame) -> pd.DataFrame:
    return df[(df["date"] >= CRASH_START) & (df["date"] <= CRASH_END)]

def out_crash(df: pd.DataFrame) -> pd.DataFrame:
    return df[(df["date"] < CRASH_START) | (df["date"] > CRASH_END)]

print(f"\n==================================================")
print(f"【エントリーシグナルの勝率】急落期間 vs 通常期間 (10営業日後)")
print(f"==================================================")
if not all_signal_events.empty:
    crash_stats = aggregate_stats(in_crash(all_signal_events))
    normal_stats = aggregate_stats(out_crash(all_signal_events))
    all_names = sorted(set(crash_stats) | set(normal_stats))
    for name in all_names:
        c = crash_stats.get(name, {}).get("horizons", {}).get("10")
        n = normal_stats.get(name, {}).get("horizons", {}).get("10")
        print(f"\n・{name}")
        if c:
            print(f"    急落期間  : n={c['n']:4d}  勝率={c['win_rate_pct']:5.1f}%  平均リターン={c['avg_return_pct']:+6.2f}%")
        else:
            print(f"    急落期間  : イベントなし")
        if n:
            print(f"    通常期間  : n={n['n']:5d}  勝率={n['win_rate_pct']:5.1f}%  平均リターン={n['avg_return_pct']:+6.2f}%")
        else:
            print(f"    通常期間  : イベントなし")
else:
    print("シグナルイベントなし")

print(f"\n==================================================")
print(f"【exitルール別 成績】急落期間 vs 通常期間")
print(f"==================================================")
if not all_exit_events.empty:
    crash_exit_stats = aggregate_exit_stats(in_crash(all_exit_events))
    normal_exit_stats = aggregate_exit_stats(out_crash(all_exit_events))
    all_names = sorted(set(crash_exit_stats) | set(normal_exit_stats))
    for name in all_names:
        print(f"\n・{name}")
        for rule in EXIT_RULES:
            c = crash_exit_stats.get(name, {}).get(rule)
            n = normal_exit_stats.get(name, {}).get(rule)
            label = EXIT_RULE_LABELS.get(rule, rule)
            if c:
                print(f"    [急落]{label:<28} n={c['n']:4d}  勝率={c['win_rate_pct']:5.1f}%  平均={c['avg_return_pct']:+6.2f}%  PF={c['profit_factor']:5.2f}")
            if n:
                print(f"    [通常]{label:<28} n={n['n']:5d}  勝率={n['win_rate_pct']:5.1f}%  平均={n['avg_return_pct']:+6.2f}%  PF={n['profit_factor']:5.2f}")
else:
    print("exitイベントなし")

print(f"\n==================================================")
