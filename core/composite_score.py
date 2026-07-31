"""
複合スコアリングエンジン。

generate_report.py が銘柄ごとに算出する複数の判定要素(テクニカルパターン・ROE・PBR・
Yahoo投資家心理・市場レジーム)を、fx-signal-monitorの星評価方式にならって加点式の
単一スコアに統合する。

配点方針:
  - テクニカルパターン(【極致的シグナル】)は、core/signal_backtest.py のバックテスト結果
    (実測勝率)に連動させる。勝率が高いほど高得点、未検証パターンは0点。
    複数の技術指標(RSI・MACD・移動平均)を単純に足し合わせても精度が上がらないことが
    実証済み(むしろ悪化するケースがあった)ため、各要素は「勝率で裏付けられたものだけ」
    加点する設計にしている。
  - パターン点には市場レジーム係数を掛ける。generate_report.py側は「モメンタム継続」系の
    シグナル発火自体を下落レジーム中は止めているが、決算PEAD狙い・大口介入・極致的強気買い・
    ファンダメンタルズ良好はレジームゲートがかかっていないため、下落/判定不能レジームでは
    ここでパターン点を半減させる(run_regime_backtest.pyの検証でこれらの地合いでは
    シグナルの信頼性が全般に低下することが分かっているため)。「押し目買い(日経7万シナリオ)」
    のみ下落局面でもむしろ成績が改善することが同検証で確認済みのため割り引かない。
  - ROE・PBR・Yahoo投資家心理は現時点では未検証(時系列データが取得できないため)、
    かつ複数一致しても検証済みパターン点ほどの証拠力はないとみなし、3要素合計の寄与を
    ±1点にキャップする(以前は最大±3点まで単純加算しており、未検証要素が検証済み
    パターン点(最大3点)と同格に扱われてしまっていた)。
"""

from typing import Any, Dict, List, Optional

from core.signal_backtest import load_stats

# パターンスコアの判定に使うホライゾン(営業日)。core/exit_backtest.pyの2026-08-01の再検証で
# モメンタム継続系の推奨exitルールが「25日線/75日線デッドクロスまで保有」(平均保有68〜86営業日)
# に変わったため、それに合わせて60営業日(約3ヶ月)を基準にする。20営業日基準のままだと、
# 実際の推奨保有期間よりずっと短い期間の勝率でパターン点を決めてしまい整合しなくなるため。
PATTERN_SCORE_HORIZON = 60

# 下落/判定不能レジーム中にパターン点を割り引く係数(0〜1)。
REGIME_DOWNTREND_PATTERN_FACTOR = 0.5

# 未検証要素(ROE・PBR・Yahoo投資家心理)の合計寄与の上限(絶対値)。
UNVERIFIED_SCORE_CAP = 1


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

    # 往復取引コスト控除後(net)の勝率を優先して使う。売買手数料・スリッページを引くと
    # 見かけ上のエッジが消えるシグナルを高得点にしないため(win_rate_pct_netがない古い
    # キャッシュとの後方互換のためフォールバックも残す)。
    win_rate = h.get("win_rate_pct_net", h["win_rate_pct"])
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


# 下落局面でもrun_regime_backtest.pyの検証で成績が崩れなかった(むしろ改善した)パターン。
# これらはレジーム係数による割引の対象外にする。
REGIME_EXEMPT_SIGNALS = {"押し目買い(日経7万シナリオ)"}


def _regime_factor(extreme_signal: str, market_downtrend_regime: Optional[bool]) -> float:
    """
    市場全体が下落トレンド、またはレジーム判定不能(データ不足)の場合にパターン点を割り引く係数。

    generate_report.py側は「モメンタム継続」系シグナルの発火自体をこのレジームでは止めているが、
    決算PEAD狙い・大口介入・極致的強気買い・ファンダメンタルズ良好にはレジームゲートが
    かかっていないため、ここで一律に割り引く。押し目買い(日経7万シナリオ)のみ
    run_regime_backtest.pyで下落局面での頑健性が確認済みのため対象外。
    """
    if extreme_signal in REGIME_EXEMPT_SIGNALS:
        return 1.0
    if market_downtrend_regime is not False:  # True(下落) または None(判定不能)
        return REGIME_DOWNTREND_PATTERN_FACTOR
    return 1.0


def compute_composite_score(row: Dict[str, Any]) -> Dict[str, Any]:
    """
    generate_report.pyの1銘柄分の結果行(dict)から複合スコアを算出する。

    戻り値:
        score: 整数スコア
        stars: "★★★☆☆☆☆"形式の星評価(0〜7、スコアをそのまま★の数として表示)
        breakdown: スコアの内訳(日本語の説明リスト)
    """
    breakdown: List[str] = []
    score = 0

    extreme_signal = row.get("【極致的シグナル】", "中立")
    pattern_pts = _pattern_score(extreme_signal)
    if pattern_pts:
        market_downtrend_regime = row.get("市場下落レジーム中")
        regime_factor = _regime_factor(extreme_signal, market_downtrend_regime)
        adjusted_pts = int(pattern_pts * regime_factor)
        if regime_factor < 1.0:
            breakdown.append(
                f"パターン「{extreme_signal}」: +{pattern_pts}点 × 地合い係数{regime_factor}"
                f"(下落/判定不能レジームにつき割引) = +{adjusted_pts}"
            )
        else:
            breakdown.append(f"パターン「{extreme_signal}」: +{adjusted_pts}")
        score += adjusted_pts

    # ROE・PBR・Yahoo投資家心理は未検証のため、個別にはそれぞれ±1点でも合計は±1点にキャップする
    # (以前は単純加算しており、未検証3要素が検証済みパターン点(最大3点)と同格に扱われていた)。
    unverified_pts = 0
    unverified_notes: List[str] = []

    roe = row.get("ROE(%)")
    if roe is not None and roe >= 8.0:
        unverified_notes.append("ROE 8%以上(株主資本コスト基準クリア、未検証): +1")
        unverified_pts += 1

    pbr = row.get("PBR(倍)")
    theoretical_pbr = row.get("理論PBR(倍)")
    if pbr is not None and theoretical_pbr is not None:
        diff = pbr - theoretical_pbr
        if diff < -0.2:
            unverified_notes.append("PBR割安(理論値比、未検証): +1")
            unverified_pts += 1
        elif diff > 0.2:
            unverified_notes.append("PBR割高(理論値比、未検証): -1")
            unverified_pts -= 1

    buy_pct = row.get("Yahoo 買いたい(%)")
    sell_pct = row.get("Yahoo 売りたい(%)")
    if buy_pct is not None and sell_pct is not None:
        if buy_pct > sell_pct:
            unverified_notes.append("Yahoo投資家心理 買い優勢(未検証): +1")
            unverified_pts += 1
        elif sell_pct > buy_pct:
            unverified_notes.append("Yahoo投資家心理 売り優勢(未検証): -1")
            unverified_pts -= 1

    capped_pts = max(-UNVERIFIED_SCORE_CAP, min(UNVERIFIED_SCORE_CAP, unverified_pts))
    breakdown.extend(unverified_notes)
    if capped_pts != unverified_pts:
        breakdown.append(
            f"(未検証3要素の合計{unverified_pts:+d}点は、検証済みパターン点より弱い根拠のため"
            f"±{UNVERIFIED_SCORE_CAP}点にキャップ → {capped_pts:+d})"
        )
    score += capped_pts

    # スコアは負の値を0点に切り詰め、5段階の星に圧縮せずそのまま★の数として表示する
    # (1点刻みの違いをつぶさないため)。パターン3点+未検証キャップ1点で理論上限は4点。
    stars_count = max(0, min(7, score))

    return {
        "score": score,
        "stars": "★" * stars_count + "☆" * (7 - stars_count),
        "stars_count": stars_count,
        "breakdown": breakdown,
    }
