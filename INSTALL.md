# 📦 インストール手順

## ステップ1: ファイルの配置

1. ダウンロードした `minkabu_streamlit_app.zip` を解凍
2. 解凍したすべてのファイルを既存の `minkabu_analyzer` フォルダにコピー

**コピーするファイル:**
```
C:\Users\user\.gemini\antigravity\scratch\minkabu_analyzer\
├── minkabu_app.py          ← NEW
├── requirements.txt         ← NEW
├── README.md                ← NEW
├── QUICKSTART.md            ← NEW
├── run_app.bat              ← NEW
├── run_app.sh               ← NEW
├── setup.bat                ← NEW
├── setup.sh                 ← NEW
│
├── generate_report.py       (既存)
├── sbi_report_scraper.py    (既存)
├── script.js                (既存)
└── ... (その他の既存ファイル)
```

---

## ステップ2: セットアップ（初回のみ）

### Windows の場合
1. `setup.bat` をダブルクリック
2. 黒い画面が開き、ライブラリがインストールされます（3〜5分）
3. 「セットアップ完了！」と表示されたら Enter キー

### Mac/Linux の場合
1. ターミナルを開く
2. 以下を実行:
```bash
cd C:\Users\user\.gemini\antigravity\scratch\minkabu_analyzer
chmod +x setup.sh
./setup.sh
```

---

## ステップ3: アプリ起動

### Windows の場合
`run_app.bat` をダブルクリック

### Mac/Linux の場合
```bash
./run_app.sh
```

→ ブラウザが自動的に開き、ダッシュボードが表示されます！

---

## 🎯 初回起動時の手順

1. サイドバーで「🔄 最新データを取得」を選択
2. 20〜30分待つ（100銘柄のデータを取得・分析）
3. 完了後、データが自動保存されます
4. 次回からは「💾 保存済みデータを表示」で即座に表示可能

---

## 📺 YouTube 動画撮影の流れ

### 事前準備（撮影前日）
1. `run_app.bat` を起動
2. 「最新データを取得」を実行
3. 完了を待つ（この間に撮影台本作成など）

### 撮影当日
1. `run_app.bat` を起動
2. 「保存済みデータを表示」を選択（即座に表示）
3. 画面録画開始
4. 各タブを順番に解説:
   - **タブ1: 全銘柄一覧** - フィルター機能をデモ
   - **タブ2: 厳選銘柄** - AI推奨銘柄を紹介
   - **タブ3: シグナル分析** - 市場全体の傾向を解説
   - **タブ4: 個別銘柄詳細** - 注目銘柄を深掘り

---

## 💡 Troubleshooting

### ブラウザが開かない
手動で以下にアクセス: `http://localhost:8501`

### "streamlit: command not found"
```bash
pip install streamlit
```

### ポートが使用中
```bash
streamlit run minkabu_app.py --server.port 8502
```

---

## ✅ 完了！

これで株式売買シグナル分析ダッシュボードが使えるようになりました。

詳細は `README.md` と `QUICKSTART.md` を参照してください。
