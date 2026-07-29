# RSI研究およびシステム抜本改造 タスクリスト

- [x] **フェーズ1: フォルダ構造と基盤モジュールの再構築**
  - [x] ディレクトリ構造（`core/`, `data/`, `app/`）の作成
  - [x] `data/fetcher.py`: yfinanceデータ取得とキャッシング機構の実装

- [x] **フェーズ2: RSI研究・テクニカル計算コアモジュールの開発 (`core/rsi.py`)**
  - [x] Wilder's RSI および Cutler's RSI アルゴリズムの実装
  - [x] RSI期間・パラメータ変更ロジックの実装
  - [x] ダイバージェンス（Bullish/Bearish Divergence）自動検出アルゴリズムの実装
  - [x] RSI Signal Line, RSI Bollinger Bands, RSI MA の計算機能実装

- [x] **フェーズ3: バックテスト・パフォーマンス検証エンジンの開発 (`core/backtest.py`)**
  - [x] RSI単体ストラテジー（70/30逆張り、50クロスオーバー、ダイバージェンス等）のバックテスト
  - [x] トレンドフィルター（例: 200日移動平均線）併用時のフィルタリングロジック
  - [x] パフォーマンス指標算出（勝率, PF, Sharpe, Max Drawdown, 累計リターン）
  - [x] RSI期間・閾値の感度分析（グリッドサーチ/パラメータスイープ）機能

- [x] **フェーズ4: 統合ダッシュボードWeb UIの開発 (`app/main.py`)**
  - [x] Plotlyを活用した高度なインタラクティブチャート（価格・RSI・ダイバージェンス描画）
  - [x] 銘柄選定・期間選択UI
  - [x] RSI研究・バックテスト比較タブの構築
  - [x] RSI研究レポート自動出力機能

- [x] **フェーズ5: 動作検証とドキュメント作成**
  - [x] 各モジュールの単体・統合動作テスト
  - [x] `docs/rsi_research_and_refactoring/walkthrough.md` の作成
