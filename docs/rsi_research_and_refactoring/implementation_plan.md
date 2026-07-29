# RSI研究および株式分析システム抜本改造 実装計画

`minkabu_analyzer` をクリーンなモジュール構造に刷新し、RSI（相対力指数）の網羅的研究（各種算出式、ダイバージェンス検出、バックテスト、複合指標検証）と対話型分析ダッシュボードを構築します。

## ユーザーレビュー事項

> [!IMPORTANT]
> 既存のスクリプト群（`minkabu_app_ai.py`, `generate_report.py`等）は残しつつ、新アーキテクチャのモジュール (`core/`, `data/`, `app/`) を作成します。新しいエントリーポイントは `app/main.py` (Streamlit) となります。

## 提案する変更

### ディレクトリ構造
```
minkabu_analyzer/
├── core/
│   ├── __init__.py
│   ├── rsi.py          # RSI計算(Wilder/Cutler)、ダイバージェンス検出、RSIバンド
│   └── backtest.py     # RSIバックテスト、パフォーマンス指標(PF, 勝率, MaxDD)
├── data/
│   ├── __init__.py
│   └── fetcher.py      # yfinanceデータの取得、ローカルキャッシュ管理
├── app/
│   ├── __init__.py
│   └── main.py         # 新・分析ダッシュボード (Streamlit + Plotly)
└── docs/
    └── rsi_research_and_refactoring/
        ├── task.md
        ├── implementation_plan.md
        └── walkthrough.md
```

#### [NEW] [core/rsi.py](file:///C:/Users/user/.gemini/antigravity/scratch/minkabu_analyzer/core/rsi.py)
- Wilder's RSI, Cutler's RSI の計算
- RSIダイバージェンス（Bullish/Bearish Divergence）のピーク/ボトム検出による同定アルゴリズム
- RSI Signal Line (RSIのSMA/EMA), RSI Bollinger Bandsの計算

#### [NEW] [core/backtest.py](file:///C:/Users/user/.gemini/antigravity/scratch/minkabu_analyzer/core/backtest.py)
- RSI売買シグナルシミュレーション（逆張り, ダイバージェンス, トレンドフィルター併用）
- 資産推移・勝率・プロフィットファクター・シャープレシオ・最大ドローダウン算出
- RSI期間（7〜30日）× 閾値（20/80, 30/70等）のパラメータグリッドサーチ

#### [NEW] [data/fetcher.py](file:///C:/Users/user/.gemini/antigravity/scratch/minkabu_analyzer/data/fetcher.py)
- `yfinance` を活用した株価履歴取得
- CSV/Parquet等によるローカルデータキャッシュ機能

#### [NEW] [app/main.py](file:///C:/Users/user/.gemini/antigravity/scratch/minkabu_analyzer/app/main.py)
- モダンスタイリングを施したStreamlitダッシュボード
- 1. 個別銘柄のRSI詳細分析＆ダイバージェンス視覚化
- 2. RSI研究・感度分析・バックテストシミュレーター
- 3. 日本主要銘柄のRSIスクリーニング機能

---

## 検証計画

### 自動テスト / バックテスト検証
- テストデータ（日経平均・トヨタ自動車等）に対するRSI値の整合性検証スクリプトの実行
- ダイバージェンス検出ロジックのエッジケーステスト

### 手動検証
- `streamlit run app/main.py` によるダッシュボード起動とUIインタラクション動作確認
