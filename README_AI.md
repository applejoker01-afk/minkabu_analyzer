# 📈 株式売買シグナル分析システム - AI強化版

**Claude API統合による次世代株式分析プラットフォーム**

![Python](https://img.shields.io/badge/Python-3.8%2B-blue)
![Streamlit](https://img.shields.io/badge/Streamlit-1.31.0-red)
![Claude](https://img.shields.io/badge/Claude-Sonnet%204-purple)
![License](https://img.shields.io/badge/License-MIT-green)

---

## 🎯 3つの主要アップグレード

このプロジェクトでは、既存の `minkabu_analyzer` を3つの方向で強化しました:

### 1️⃣ SBIレポートスクレイパーのClaude化
- **Gemini → Claude Sonnet 4** へのアップグレード
- より高度な市場分析と投資戦略提案
- 構造化されたMarkdownレポート出力

### 2️⃣ StreamlitアプリへのAI機能統合
- **個別銘柄の詳細レポート自動生成**
- **複数銘柄の比較分析**
- **ポートフォリオ最適化提案**
- 新しい「🤖 AI分析」タブを追加

### 3️⃣ Claude Code開発環境
- **Agentic Coding**: AIが自律的にコード作成・デバッグ
- **MCP統合**: Google Drive、Slack、データベースとの連携
- **開発効率の大幅向上**

---

## 📦 ファイル構成

### 新規追加ファイル

```
minkabu_analyzer/
│
├── 🆕 minkabu_app_ai.py            # AI強化版Streamlitアプリ
├── 🆕 sbi_report_scraper_claude.py # Claude版SBIスクレイパー
├── 🆕 CLAUDE_CODE_SETUP.md         # Claude Code セットアップガイド
├── 🆕 .env.example                 # 環境変数テンプレート
│
├── minkabu_app.py                  # 既存のStreamlitアプリ（そのまま使用可能）
├── requirements.txt                # 更新版（Claude API追加）
├── README_AI.md                    # このファイル
│
└── ... (既存ファイル)
```

---

## 🚀 クイックスタート

### ステップ1: API キーの設定

1. `.env.example` を `.env` にコピー
2. 以下を編集:

```bash
# Anthropic API キー（必須）
ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxxx

# SBI証券ログイン情報（SBIスクレイパー使用時のみ）
SBI_USER_ID=your_user_id
SBI_PASSWORD=your_password
```

**API キーの取得:**
- Anthropic: [console.anthropic.com](https://console.anthropic.com/)

### ステップ2: ライブラリのインストール

```bash
pip install -r requirements.txt
```

### ステップ3: アプリケーション起動

**AI強化版（推奨）:**
```bash
streamlit run minkabu_app_ai.py
```

**通常版:**
```bash
streamlit run minkabu_app.py
```

---

## 🤖 AI機能の使い方

### 1️⃣ SBIレポート分析（Claude版）

```bash
python sbi_report_scraper_claude.py
```

**出力:**
- `sbi_report_claude_summary.md` - Claudeによる詳細な市場分析レポート

**レポート内容:**
- 📊 市場概況サマリー
- 🌍 マクロ経済環境
- 📈 セクター別トレンド
- 🎯 注目個別銘柄
- ⚠️ リスク要因
- 💡 投資戦略の提案（短期・中期・長期）

### 2️⃣ Streamlit AI機能

アプリ起動後、「🤖 AI分析（Claude）」タブで以下が利用可能:

#### 📄 個別銘柄の詳細レポート
1. 銘柄を選択
2. 「🤖 Claude でレポート生成」をクリック
3. 以下が自動生成:
   - 投資判断サマリー
   - バリュエーション分析
   - テクニカル分析
   - リスク要因
   - 具体的な投資戦略

#### 🔍 複数銘柄の比較分析
1. 2〜5銘柄を選択
2. 「🤖 Claude で比較分析」をクリック
3. 推奨順位と各銘柄の強み・弱みが表示

#### 💼 ポートフォリオ提案
1. 投資予算を入力（例: ¥1,000,000）
2. 「🤖 Claude でポートフォリオ最適化」をクリック
3. 分散投資プランが自動生成

---

## 💻 Claude Code 開発環境

### インストール

```bash
npm install -g @anthropic-ai/claude-code
```

### 基本的な使い方

```bash
cd /path/to/minkabu_analyzer
claude-code
```

**プロンプト例:**
```
Optimize generate_report.py to analyze stocks in parallel using asyncio. 
Target completion time: under 10 minutes.
```

Claudeが自律的に:
1. コードを分析
2. 並列処理版を実装
3. テストを実行
4. デバッグ
5. 最終版を保存

**詳細:** `CLAUDE_CODE_SETUP.md` を参照

---

## 📊 機能比較表

| 機能 | 通常版 | AI強化版 | Claude Code |
|------|--------|---------|-------------|
| 基本データ分析 | ✅ | ✅ | ✅ |
| シグナル検出 | ✅ | ✅ | ✅ |
| リスク管理 | ✅ | ✅ | ✅ |
| 個別銘柄レポート | ❌ | ✅ | - |
| 比較分析 | ❌ | ✅ | - |
| ポートフォリオ提案 | ❌ | ✅ | - |
| SBIレポート要約 | ✅ (Gemini) | ✅ (Claude) | - |
| コード自動生成 | ❌ | ❌ | ✅ |
| MCP統合 | ❌ | ❌ | ✅ |

---

## 🎥 YouTube動画撮影での活用

### 推奨ワークフロー

#### 1. 事前準備（撮影前日）

**データ収集:**
```bash
streamlit run minkabu_app_ai.py
```
- 「🔄 最新データを取得」を実行（20〜30分）

**SBIレポート分析:**
```bash
python sbi_report_scraper_claude.py
```
- 市場全体の動向を把握

#### 2. 撮影当日

**アプリ起動:**
```bash
streamlit run minkabu_app_ai.py
```
- 「💾 保存済みデータを表示」で即座に表示

**撮影シナリオ例:**

1. **イントロ（3分）**
   - 「🤖 AI分析」タブでSBIレポートサマリーを紹介
   - 今週の市場動向を解説

2. **注目銘柄紹介（10分）**
   - 「⭐ 厳選銘柄」タブで候補を表示
   - 気になる銘柄を「🤖 AI分析」で詳細レポート生成
   - Claudeの分析を画面共有しながら解説

3. **ポートフォリオ提案（5分）**
   - 「💼 ポートフォリオ提案」でAIが最適化
   - 分散投資の考え方を説明

4. **まとめ（2分）**
   - リスク管理の重要性を強調
   - 次回予告

---

## 🛠️ 高度な使い方

### データベース統合（Claude Code使用）

**タスク:** SQLiteで履歴データを管理

```bash
claude-code
```

**プロンプト:**
```
Create a stock history tracking system using SQLite:
1. Design schema for daily snapshots
2. Modify generate_report.py to save to database
3. Add Streamlit tab "📊 履歴分析" with trend charts
```

### 自動レポート配信

**タスク:** 毎週月曜日にレポートをメール配信

```bash
claude-code
```

**プロンプト:**
```
Create automated weekly report system:
- Schedule: Every Monday 7:00 AM
- Generate report with Claude API
- Create PDF and send via email
- Use Windows Task Scheduler
```

---

## 💡 ベストプラクティス

### AI機能の効果的な活用

#### 1. 個別銘柄レポート
- **使用場面:** YouTube動画で詳しく解説する銘柄
- **メリット:** 客観的な視点、見落としがちなリスクの指摘
- **注意:** AIの判断を鵜呑みにせず、自分でも確認

#### 2. 比較分析
- **使用場面:** 似た業種の銘柄でどれを選ぶか迷う時
- **メリット:** 多角的な比較、優先順位の明確化
- **注意:** 最終判断は自己責任で

#### 3. ポートフォリオ提案
- **使用場面:** 資産配分の参考として
- **メリット:** 分散投資の具体案、リスク管理の視点
- **注意:** 投資助言ではない、あくまで参考情報

### コスト管理

**Claude API 使用料金（目安）:**
- 個別銘柄レポート: 約$0.05〜0.10/回
- 比較分析: 約$0.03〜0.07/回
- ポートフォリオ提案: 約$0.10〜0.15/回

**節約のコツ:**
- 本当に必要な時だけAI機能を使用
- まずは通常のデータ分析で絞り込み
- AIは最終確認として活用

---

## 🚨 注意事項

### 免責事項
- このツールは**投資判断の補助**であり、投資助言ではありません
- AIの分析結果は参考情報であり、正確性は保証されません
- 投資判断は自己責任で行ってください
- 過去の実績は将来の成果を保証しません

### セキュリティ
- `.env` ファイルは**絶対に**共有しない
- API キーは定期的に更新
- GitHubにコミットする際は `.gitignore` に `.env` を追加

---

## 📞 サポート

### トラブルシューティング

**Q: Claude API が動作しない**
A: `.env` ファイルの `ANTHROPIC_API_KEY` を確認

**Q: "anthropic module not found"**
A: `pip install anthropic` を実行

**Q: API使用量が多すぎる**
A: AI機能は必要な時だけ使用。通常分析で絞り込んでから

### 詳細ドキュメント
- `INSTALL.md` - インストール手順
- `QUICKSTART.md` - クイックスタート
- `USAGE_EXAMPLES.md` - 使用例
- `CLAUDE_CODE_SETUP.md` - Claude Code 開発環境

---

## 🔄 更新履歴

### v2.0.0 (2026-05-11) - AI強化版
- ✨ Claude Sonnet 4 統合
- ✨ AI分析機能（個別レポート、比較、ポートフォリオ）
- ✨ SBIスクレイパーのClaude化
- ✨ Claude Code 開発環境ガイド
- 📚 詳細ドキュメント追加

### v1.0.0 (2026-05-11) - 初回リリース
- 🎉 Streamlit Webアプリケーション化
- 📊 4タブ構成のダッシュボード
- 💾 データフィルタリング・CSVダウンロード

---

## 👤 作成者

**ゆっくり保守るナナ**
- YouTube: [ゆっくり保守るナナ](https://www.youtube.com/@ゆっくり保守るナナ)
- 専門: AI専門看護師、終末期ケア、認知症ケア

---

## 📝 ライセンス

MIT License

---

**次世代AI技術で、より賢い投資判断を！**
