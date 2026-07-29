# 🛠️ Claude Code 開発環境セットアップガイド

## 📋 目次
1. [Claude Code とは](#claude-code-とは)
2. [インストール方法](#インストール方法)
3. [MCP Server 設定](#mcp-server-設定)
4. [開発ワークフロー](#開発ワークフロー)
5. [実践例: minkabu_analyzer の改善](#実践例-minkabu_analyzer-の改善)

---

## 🤖 Claude Code とは

**Claude Code** は Anthropic が提供するコマンドラインAIコーディングツールです。

### 主な機能
- **Agentic Coding**: Claudeが自律的にコードを書き、実行、デバッグ
- **MCP統合**: Model Context Protocol でツールやデータソースを連携
- **ターミナル操作**: コマンドラインから直接Claudeにタスクを委譲

### 従来のAIコーディング vs Claude Code

| 項目 | 従来（GitHub Copilot等） | Claude Code |
|------|------------------------|-------------|
| 動作モード | 補完・提案 | 自律的な実行 |
| ファイル操作 | 手動 | 自動 |
| デバッグ | 手動 | 自動的に試行錯誤 |
| MCP統合 | なし | あり（API、DB等と連携） |

---

## 📥 インストール方法

### 前提条件
- **Node.js 18以上**: [nodejs.org](https://nodejs.org/)
- **Anthropic API キー**: [console.anthropic.com](https://console.anthropic.com/)

### ステップ1: Node.js のインストール確認

```bash
node --version
```

出力例: `v20.x.x` （18以上であればOK）

### ステップ2: Claude Code のインストール

```bash
npm install -g @anthropic-ai/claude-code
```

### ステップ3: API キーの設定

**Windows (PowerShell):**
```powershell
$env:ANTHROPIC_API_KEY="your_api_key_here"

# 永続化（環境変数に追加）
[System.Environment]::SetEnvironmentVariable("ANTHROPIC_API_KEY", "your_api_key_here", "User")
```

**Mac/Linux (bash/zsh):**
```bash
export ANTHROPIC_API_KEY="your_api_key_here"

# 永続化（.bashrc または .zshrc に追加）
echo 'export ANTHROPIC_API_KEY="your_api_key_here"' >> ~/.bashrc
source ~/.bashrc
```

### ステップ4: インストール確認

```bash
claude-code --version
```

---

## 🔧 MCP Server 設定

### MCP (Model Context Protocol) とは

Claudeが外部ツール・データソースと連携するためのプロトコル。

**利用可能なMCPツール:**
- **Google Drive**: ドキュメント、スプレッドシート
- **Gmail**: メール送受信
- **Google Calendar**: スケジュール管理
- **Slack**: メッセージング
- **データベース**: PostgreSQL, MySQL, SQLite
- **Web API**: カスタムAPIとの連携

### 設定ファイル: `mcp_config.json`

minkabu_analyzer プロジェクトの MCP 設定例:

```json
{
  "mcpServers": {
    "filesystem": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem", "C:\\Users\\user\\.gemini\\antigravity\\scratch\\minkabu_analyzer"],
      "env": {}
    },
    "google-drive": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-gdrive"],
      "env": {
        "GDRIVE_CLIENT_ID": "your_client_id",
        "GDRIVE_CLIENT_SECRET": "your_client_secret"
      }
    },
    "sqlite": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-sqlite", "--db-path", "./data/stocks.db"],
      "env": {}
    }
  }
}
```

### 設定ファイルの配置

**Windows:**
```
%APPDATA%\Claude\claude_desktop_config.json
```

**Mac:**
```
~/Library/Application Support/Claude/claude_desktop_config.json
```

**Linux:**
```
~/.config/Claude/claude_desktop_config.json
```

---

## 💻 開発ワークフロー

### 基本的な使い方

#### 1. プロジェクトディレクトリに移動

```bash
cd C:\Users\user\.gemini\antigravity\scratch\minkabu_analyzer
```

#### 2. Claude Code を起動

```bash
claude-code
```

#### 3. タスクを指示

**例: バグ修正**
```
Please fix the error in sbi_report_scraper.py where the Chrome driver fails to start
```

**例: 新機能追加**
```
Add a feature to minkabu_app.py that exports filtered stocks to PDF
```

**例: リファクタリング**
```
Refactor generate_report.py to use async/await for parallel stock analysis
```

#### 4. Claude が自律的に作業

- ファイルを読む
- コードを書く
- テストを実行
- エラーをデバッグ
- 結果を報告

---

## 🎯 実践例: minkabu_analyzer の改善

### ケース1: パフォーマンス最適化

**タスク**: 100銘柄の分析を並列化して高速化

**コマンド:**
```bash
claude-code
```

**プロンプト:**
```
Optimize generate_report.py to analyze stocks in parallel using asyncio and aiohttp. Current implementation takes 20-30 minutes, target is under 10 minutes.

Requirements:
1. Use asyncio for concurrent HTTP requests
2. Implement rate limiting (max 10 requests/second)
3. Add progress indicator
4. Maintain compatibility with existing Excel output
```

**Claude の作業フロー:**
1. `generate_report.py` を読んで現在の実装を理解
2. asyncio を使った並列処理版を作成
3. テストを実行してパフォーマンスを検証
4. エラーがあれば自動的に修正
5. 最終版を保存

### ケース2: 新機能追加

**タスク**: Streamlit アプリにアラート機能を追加

**プロンプト:**
```
Add an alert feature to minkabu_app.py that:
1. Monitors user-specified stocks in real-time
2. Sends email notification when signal changes to "極致的 強気買い"
3. Uses SMTP for email sending
4. Adds a new tab "⏰ アラート設定" to the dashboard

Configuration should be stored in alerts_config.json
```

**Claude の作業:**
- 既存コードを分析
- アラート機能を実装
- 新しいタブを追加
- 設定ファイルのI/Oを実装
- テストを実行

### ケース3: MCP統合

**タスク**: Google Sheets とデータ同期

**プロンプト:**
```
Integrate Google Sheets MCP server to:
1. Auto-upload filtered stocks to a Google Sheet daily
2. Create a new sheet with timestamp
3. Format cells with conditional formatting (green for buy signals)
4. Share sheet URL in the Streamlit dashboard

Use the configured MCP Google Drive server
```

**必要な MCP 設定:**
```json
{
  "mcpServers": {
    "google-drive": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-gdrive"],
      "env": {
        "GDRIVE_CLIENT_ID": "...",
        "GDRIVE_CLIENT_SECRET": "..."
      }
    }
  }
}
```

---

## 🔥 高度な使用例

### データベース統合

**タスク**: SQLite で履歴データを管理

**MCP 設定:**
```json
{
  "mcpServers": {
    "sqlite": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-sqlite", "--db-path", "./data/stocks_history.db"],
      "env": {}
    }
  }
}
```

**プロンプト:**
```
Create a stock history tracking system:
1. Design SQLite schema for daily stock snapshots
2. Modify generate_report.py to save results to database
3. Add a new Streamlit tab "📊 履歴分析" showing:
   - Price trends over time
   - Signal change history
   - ROE/PBR evolution charts
4. Use the configured SQLite MCP server
```

### 自動レポート生成

**タスク**: 毎週月曜日に投資レポートを生成して配信

**プロンプト:**
```
Create an automated weekly report system:
1. Schedule: Every Monday 7:00 AM
2. Actions:
   - Run generate_report.py
   - Generate summary with Claude API
   - Create PDF report
   - Send via email to specified addresses
3. Use Windows Task Scheduler (or cron on Linux)
4. Add logging to ./logs/weekly_report.log
```

---

## 📚 ベストプラクティス

### 1. プロンプトの書き方

**悪い例:**
```
Fix the code
```

**良い例:**
```
Fix the TypeError in line 45 of generate_report.py where pd.isna() 
is called on None. The function should handle None values gracefully 
and return a default value instead.
```

### 2. ファイル構造の維持

Claude Code は既存のファイル構造を尊重します。大規模な変更の場合は:

```
Before making changes, please:
1. Create a backup in ./backups/
2. Explain the proposed changes
3. Wait for my confirmation
4. Then implement the changes
```

### 3. テストの自動化

```
After implementing the feature:
1. Write unit tests in ./tests/
2. Run all tests with pytest
3. Only commit if all tests pass
4. Update README.md with usage examples
```

### 4. セキュリティ

**API キーの管理:**
```
Important: Never hardcode API keys in source files.
Always use environment variables or .env files.
Add .env to .gitignore.
```

---

## 🚀 次のステップ

### 学習リソース

1. **Claude Code 公式ドキュメント**
   - [https://docs.claude.com/en/docs/build-with-claude/claude-code](https://docs.claude.com/en/docs/build-with-claude/claude-code)

2. **MCP プロトコル仕様**
   - [https://modelcontextprotocol.io](https://modelcontextprotocol.io)

3. **MCP Server 一覧**
   - [https://github.com/modelcontextprotocol/servers](https://github.com/modelcontextprotocol/servers)

### プロジェクトで試すべきこと

1. **非同期処理の導入** - 分析速度を3-5倍に高速化
2. **データベース履歴管理** - 過去データのトレンド分析
3. **Google Sheets 連携** - チームでのデータ共有
4. **PDF レポート自動生成** - YouTube 動画用の資料作成
5. **Slack 通知** - シグナル変更のリアルタイム通知

---

## 💡 トラブルシューティング

### Claude Code が起動しない

```bash
# Node.js のバージョン確認
node --version

# 18未満の場合は更新
# Windows: https://nodejs.org/ からインストーラーをダウンロード
# Mac: brew install node
# Linux: nvm install 20
```

### API キーが認識されない

```bash
# 環境変数を確認
echo $ANTHROPIC_API_KEY  # Mac/Linux
echo $env:ANTHROPIC_API_KEY  # Windows PowerShell

# 設定されていない場合は再設定
```

### MCP Server が起動しない

```bash
# MCP Server のログを確認
claude-code --debug

# 設定ファイルのパスを確認
# Windows: %APPDATA%\Claude\claude_desktop_config.json
```

---

## 📌 まとめ

Claude Code を使うことで:
- ✅ コーディング速度が大幅に向上
- ✅ 複雑なリファクタリングも自動化
- ✅ MCP でツール連携が簡単
- ✅ デバッグの時間を削減

**minkabu_analyzer プロジェクトでの活用**:
1. パフォーマンス最適化
2. 新機能の追加
3. データベース統合
4. レポート自動化

Claude Code を活用して、株式分析ツールをさらにパワーアップさせましょう！
