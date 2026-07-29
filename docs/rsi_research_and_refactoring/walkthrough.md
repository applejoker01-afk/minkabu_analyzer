# RSI研究およびシステム抜本改造 変更確認・結果サマリー (Walkthrough)

## 概要

`minkabu_analyzer` をクリーンなモジュール構成へ抜本的にリファクタリングし、RSI（相対力指数）の多角的・定量的研究モジュール、**Google Gemini を筆頭としたマルチAIモデル（Gemini 2.0 / 1.5 / Claude / ルールベース）対応**、および対話型ダッシュボードを新規開発・実装しました。

---

## 主な変更内容と実装成果

### 1. アーキテクチャのモジュール化と刷新
以下の新しいディレクトリ構造を定義・実装しました：

```
minkabu_analyzer/
├── core/
│   ├── __init__.py
│   ├── rsi.py          # Wilder's/Cutler's RSI, ダイバージェンス検出, RSIバンド
│   ├── backtest.py     # バックテストエンジン, PF/勝率/MaxDD算出, グリッドサーチ
│   └── ai_analyzer.py  # Gemini / Claude / ルールベース対応 マルチAIアナライザー
├── data/
│   ├── __init__.py
│   └── fetcher.py      # yfinanceからのデータ取得＆Parquetキャッシング
├── app/
│   ├── __init__.py
│   └── main.py         # 新統合ダッシュボード (Streamlit + Plotly + マルチAI)
├── run_rsi_lab.bat     # 新ダッシュボードワンクリック起動スクリプト
└── docs/
    └── rsi_research_and_refactoring/
        ├── task.md
        ├── implementation_plan.md
        └── walkthrough.md
```

### 2. マルチAIモデル選択機能 ([core/ai_analyzer.py](file:///C:/Users/user/.gemini/antigravity/scratch/minkabu_analyzer/core/ai_analyzer.py))
- **Google Gemini (Gemini 2.0 Flash / Gemini 1.5 Flash)**:
  - 無料枠で高速・高精度な個別銘柄AI分析レポートの自動作成。
  - `.env` の `GEMINI_API_KEY` または画面のサイドバーからAPI Keyを入力可能。
- **Claude (Anthropic)**: オプション対応（課金・Keyがある場合に使用可能）。
- **ルールベース分析 (API不要・無料)**: APIキーが無い場合や通信エラー発生時に自動フォールバック。

### 3. RSI研究・アルゴリズム実装 ([core/rsi.py](file:///C:/Users/user/.gemini/antigravity/scratch/minkabu_analyzer/core/rsi.py))
- **Wilder's RSI vs Cutler's RSI**: 指数平滑版と単純移動平均版の双方に対応。
- **ダイバージェンス（逆行現象）自動検出**: 強気（Bullish）/ 弱気（Bearish）ダイバージェンスの同定。
- **RSI Band & Signal Line**: RSI自体の移動平均（Signal）およびボリンジャーバンドの算出。

### 4. バックテスト & パラメータ感度分析エンジン ([core/backtest.py](file:///C:/Users/user/.gemini/antigravity/scratch/minkabu_analyzer/core/backtest.py))
- **シミュレーション機能**: 逆張り、ダイバージェンス、RSIクロスオーバーのバックテスト。
- **トレンドフィルター**: 200日移動平均線併用によるダマシ回避効果の検証機能。
- **パラメータ感度分析 (Grid Search)**: RSI期間（7〜28日）× 売買閾値 の最適化スイープ。

---

## 起動方法

1. ディレクトリ `C:\Users\user\.gemini\antigravity\scratch\minkabu_analyzer` に移動。
2. `run_rsi_lab.bat` をダブルクリック、またはターミナルから `streamlit run app/main.py` を実行。
3. サイドバーの **「🤖 AIモデル設定」** から **Gemini 2.0 Flash** を選択してご使用いただけます。
