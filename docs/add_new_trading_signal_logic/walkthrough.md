# ウォークスルー: 新規売買シグナル思考の追加

ユーザーから提供された投資戦略に基づき、`minkabu_analyzer` のレポート生成ツール (`generate_report.py`) に新たな売買シグナルロジックを追加しました。

## 実装した変更内容

### 1. GW（ゴールデンウィーク）期間のリスク回避ロジック追加
- 実行日が「4月25日〜5月6日」に該当する場合、最も優先度の高いシグナルとして **「GW警戒(ポジション非保持推奨)」** および極致的シグナル **「GW休止(リスク回避)」** が出力されるようにしました。
- これにより、中東情勢の緊迫化、米中首脳会談による不確実性、および米国決算集中によるカレンダーリスクを機械的に回避する判断が可能となります。

### 2. 高値圏・安値圏の判定ロジック追加
- `yfinance` から取得する直近3ヶ月のヒストリカルデータから、最高値・最安値のレンジを計算しました。
- その価格レンジにおいて、現在の株価が「上位30%（高値圏）」にいるか、「下位30%（安値圏）」にいるかを判定する `is_high_zone` と `is_low_zone` の変数を新設しました。

### 3. 短期ショート＆中長期押し目買いシグナルの追加
- **短期ショート（高値圏＋上影線）**: 高値圏で「上影線（上影陽線・陰線）」が出現した場合、上値の重さや買い疲れと判断し、**「短期売り仕込み(高値圏+上影線)」** のシグナル（極致的シグナル: **「短期ショート(上値警戒)」**）を出力するようにしました。
- **中長期押し目買い（安値圏＋下影線）**: 安値圏で「下影線（下影陽線・陰線）」が出現した場合、日経平均7万円到達シナリオへの押し目であると判断し、**「中長期押し目買い(安値圏+下影線)」** のシグナル（極致的シグナル: **「押し目買い(日経7万シナリオ)」**）を出力するようにしました。

### 4. シグナル優先度の最適化
- 極致的シグナルの上書き優先順位を見直し、1位「GW休止」、2位「短期ショート」、3位「押し目買い」とし、それ以外は従来の大口介入やPBROE割高・割安シグナルとするよう調整しました。

## コードの変更箇所
```diff
--- generate_report.py
+++ generate_report.py
+import datetime
...
+    roe, vol_surge, is_lower_shadow, is_upper_shadow = None, False, False, False
+    is_high_zone, is_low_zone = False, False
     try:
...
+            # 高値圏・安値圏の判定 (3ヶ月のレンジ)
+            period_high = high.max()
+            period_low = low.min()
+            price_range = period_high - period_low
+            if price_range > 0:
+                position_pct = (latest_close - period_low) / price_range
+                is_high_zone = position_pct >= 0.7  # 上位30%
+                is_low_zone = position_pct <= 0.3   # 下位30%
...
+    # GW期間の判定
+    today_date = datetime.date.today()
+    is_gw_period = (today_date.month == 4 and today_date.day >= 25) or (today_date.month == 5 and today_date.day <= 6)
+    if is_gw_period:
+        signals.append("GW警戒(ポジション非保持推奨)")
+    if is_high_zone and is_upper_shadow:
+        signals.append("短期売り仕込み(高値圏+上影線)")
+    if is_low_zone and is_lower_shadow:
+        signals.append("中長期押し目買い(安値圏+下影線)")
...
+    if "GW警戒(ポジション非保持推奨)" in signals:
+        extreme_signal = "GW休止(リスク回避)"
+    elif "短期売り仕込み(高値圏+上影線)" in signals:
+        extreme_signal = "短期ショート(上値警戒)"
+    elif "中長期押し目買い(安値圏+下影線)" in signals:
+        extreme_signal = "押し目買い(日経7万シナリオ)"
```

## 今後の運用について
これらの変更により、次回の `run_analyzer.bat` の実行時から、最新のマクロ環境およびテクニカルロジック（GW警戒や高値・安値圏シグナル）がExcelレポートへ反映されます。現在（2026年4月末）はGW期間判定に入るため、「GW休止(リスク回避)」が頻出することが想定されます。
