"""
複合スコアリングエンジン。

generate_report.py が銘柄ごとに算出する複数の判定要素(テクニカルパターン・ROE・PBR・
Yahoo投資家心理)を、fx-signal-monitorの星評価方式にならって加点式の単一スコアに統合する。

配点方針:
  - テクニカルパターン(【極致的シグナル】)は、core/signal_backtest.py のバックテスト結果
    (実測勝率)に連動させる。勝率が高いほど高得点、未検証パターンは0点。
    複数の技術指標(RSI・MACD・移動平均)を単純に足し合わせても精度が上がらないことが
    実証済み(むしろ悪化するケースがあった)ため、各要素は「勝率で裏付けられたものだけ」
    加点する設計にしている。
  - ROE・PBR・Yahoo投資家心理は現時点では未検証(時系列データが取得できないため)なので、
    保守的に1点ずつの小さい配点に留める。
"""

from typing import Any, Dict, List, Optional

from core.signal_backtest import load_stats

# パターンスコアの判定に使うホライゾン(営業日)。20営業日=スイング〜中期(約1ヶ月)を基準にする。
PATTERN_SCORE_HORIZON = 20


def _pattern_score(extreme_signal: str, horizon: int = PATTERN_SCORE_HORIZON) -> int:
    """extreme_signalの検証済み勝率に応じて0〜3点を返す。未検証・中立は0点。"""
    if not extreme_signal or extreme_signal in ("中立", "GW休止(リスク回避)"):
        return 0

    stats = load_stats()
    if not stats:
        return 0

    entry = stats.get("stats", {}).get(extreme_signal)
    if not entry:
        return 0

    h = entry.get("horizons", {}).get(str(horizon))
    if not h:
        return 0

    win_rate = h["win_rate_pct"]
    direction = entry.get("direction")
    # 弱気シグナル(現状generate_report.pyでは実質未使用だが将来のため残す)は勝率が低いほど加点
    if direction == "bearish":
        win_rate = 100 - win_rate

    if win_rate >= 60:
        return 3
    if win_rate >= 55:
        return 2
    if win_rate >= 50:
        return 1
    return 0


def compute_composite_score(row: Dict[str, Any]) -> Dict[str, Any]:
    """
    generate_report.pyの1銘柄分の結果行(dict)から複合スコアを算出する。

    戻り値:
        score: 整数スコア(概ね-2〜7点の範囲)
        stars: "★★★☆☆☆☆"形式の星評価(0〜7、スコアをそのまま★の数として表示)
        breakdown: スコアの内訳(日本語の説明リスト)
    """
    breakdown: List[str] = []
    score = 0

    extreme_signal = row.get("【極致的シグナル】", "中立")
    pattern_pts = _pattern_score(extreme_signal)
    if pattern_pts:
        breakdown.append(f"パターン「{extreme_signal}」: +{pattern_pts}")
        score += pattern_pts

    roe = row.get("ROE(%)")
    if roe is not None and roe >= 8.0:
        breakdown.append("ROE 8%以上(株主資本コスト基準クリア): +1")
        score += 1

    pbr = row.get("PBR(倍)")
    theoretical_pbr = row.get("理論PBR(倍)")
    if pbr is not None and theoretical_pbr is not None:
        diff = pbr - theoretical_pbr
        if diff < -0.2:
            breakdown.append("PBR割安(理論値比、未検証): +1")
            score += 1
        elif diff > 0.2:
            breakdown.append("PBR割高(理論値比、未検証): -1")
            score -= 1

    buy_pct = row.get("Yahoo 買いたい(%)")
    sell_pct = row.get("Yahoo 売りたい(%)")
    if buy_pct is not None and sell_pct is not None:
        if buy_pct > sell_pct:
            breakdown.append("Yahoo投資家心理 買い優勢(未検証): +1")
            score += 1
        elif sell_pct > buy_pct:
            breakdown.append("Yahoo投資家心理 売り優勢(未検証): -1")
            score -= 1

    # スコアは0〜7点のレンジを想定(負の値は0点に切り詰め)。5段階の星に圧縮せず、
    # 0〜7点をそのまま★の数として表示する(1点刻みの違いをつぶさないため)。
    stars_count = max(0, min(7, score))

    return {
        "score": score,
        "stars": "★" * stars_count + "☆" * (7 - stars_count),
        "stars_count": stars_count,
        "breakdown": breakdown,
    }
