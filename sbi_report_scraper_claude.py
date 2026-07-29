import os
import time
from dotenv import load_dotenv
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

try:
    from anthropic import Anthropic
except ImportError:
    print("anthropic ライブラリがインストールされていません。")
    print("pip install anthropic selenium webdriver-manager beautifulsoup4 python-dotenv を実行してください。")
    exit(1)

# 環境変数の読み込み
load_dotenv()
SBI_USER_ID = os.environ.get("SBI_USER_ID")
SBI_PASSWORD = os.environ.get("SBI_PASSWORD")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")

if not SBI_USER_ID or not SBI_PASSWORD:
    print("エラー: .env ファイルに SBI_USER_ID と SBI_PASSWORD を設定してください。")
    exit(1)

if not ANTHROPIC_API_KEY:
    print("エラー: .env ファイルに ANTHROPIC_API_KEY を設定してください。")
    exit(1)

client = Anthropic(api_key=ANTHROPIC_API_KEY)

def login_sbi(driver):
    """SBI証券にログイン"""
    print("SBI証券にログイン中...")
    login_url = "https://login.sbisec.co.jp/login/entry"
    driver.get(login_url)
    
    try:
        # ID入力
        user_id_input = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.NAME, "username"))
        )
        user_id_input.send_keys(SBI_USER_ID)
        
        # パスワード入力
        password_input = driver.find_element(By.NAME, "password")
        password_input.send_keys(SBI_PASSWORD)
        
        # ログインボタンクリック
        login_button = driver.find_element(By.ID, "pw-btn")
        login_button.click()
        
        # ログイン完了を待つ
        time.sleep(4)
        
        # ログイン失敗時の手動介入
        if "login.sbisec.co.jp" in driver.current_url:
            print("【手動入力モード】自動ログインに失敗したか、追加の認証が必要です。")
            input("ブラウザで手動ログインを完了させ、トップページ等に移動してからEnterキーを押してください...")
            
        print("ログイン完了。")
    except Exception as e:
        print(f"自動ログインに失敗しました: {e}")
        print("ブラウザを起動したまま待機します。手動でログイン操作を完了させてください。")
        input("【重要】ログインが完了したら、この画面でEnterキーを押してください...")

def fetch_reports(driver, target_url):
    """レポートページからテキストを取得"""
    print("レポートページにアクセス中...")
    driver.get(target_url)
    time.sleep(5)
    
    soup = BeautifulSoup(driver.page_source, "html.parser")
    print("レポートのテキストを抽出中...")
    
    text_content = soup.get_text(separator='\n', strip=True)
    
    # トークン制限を考慮（Claude は大きなコンテキストを扱えるが、適度に絞る）
    return text_content[:100000]

def summarize_with_claude(text_content):
    """Claude APIを使用してレポートを要約"""
    print("Claude APIを使用してレポートを高度に分析中...")
    
    prompt = f"""あなたは経験豊富な金融アナリストです。以下のテキストは、SBI証券のマーケットレポートページから抽出された最新情報です。

このレポートを以下の観点から分析し、個人投資家向けの実践的な投資戦略レポートを作成してください。

# 分析観点
1. **マクロ経済環境** - 日米欧の金融政策、為替、金利動向
2. **セクター別トレンド** - 有望セクターと避けるべきセクター
3. **個別銘柄の注目ポイント** - 具体的な銘柄名があれば抽出
4. **リスク要因** - 警戒すべき市場リスク
5. **投資戦略の提案** - 短期・中期・長期の3段階で提案

# 出力形式
以下のMarkdown形式で出力してください：

## 📊 市場概況サマリー
（3-5行で要約）

## 🌍 マクロ経済環境
（主要な経済指標、金融政策、為替・金利動向）

## 📈 セクター別トレンド
### 有望セクター
- セクター名: 理由

### 避けるべきセクター
- セクター名: 理由

## 🎯 注目個別銘柄
（具体的な銘柄があれば）

## ⚠️ リスク要因
（警戒すべきポイント）

## 💡 投資戦略の提案
### 短期（1-3ヶ月）
- 具体的なアクション

### 中期（3-6ヶ月）
- 具体的なアクション

### 長期（6ヶ月以上）
- 具体的なアクション

## 📌 まとめ
（3-5行で要約）

---

【抽出元テキスト】
{text_content}
"""
    
    try:
        message = client.messages.create(
            model="claude-sonnet-4-20250514",  # 最新のClaude Sonnet 4
            max_tokens=4000,
            temperature=0.7,
            messages=[
                {"role": "user", "content": prompt}
            ]
        )
        
        # レスポンスからテキストを抽出
        response_text = message.content[0].text
        
        # 使用トークン数を表示
        print(f"\n📊 API使用状況:")
        print(f"  入力トークン: {message.usage.input_tokens:,}")
        print(f"  出力トークン: {message.usage.output_tokens:,}")
        print(f"  合計トークン: {message.usage.input_tokens + message.usage.output_tokens:,}")
        
        return response_text
        
    except Exception as e:
        error_msg = f"要約中にエラーが発生しました: {e}"
        print(error_msg)
        return f"要約に失敗しました。\n\n【エラー詳細】\n{e}"

def main():
    """メイン処理"""
    target_url = "https://site1.sbisec.co.jp/ETGate/?OutSide=on&getFlg=on&_ControlID=WPLETmgR001Control&_PageID=WPLETmgR001Mdtl30&_ActionID=DefaultAID&_DataStoreID=DSWPLETmgR001Control&burl=search_market&cat1=market&cat2=report&dir=report&file=report_top.html"
    
    options = Options()
    # プロファイル保存
    profile_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chrome_profile")
    options.add_argument(f"user-data-dir={profile_dir}")
    
    # Bot検知回避
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--window-size=1280,720")
    
    print("Chromeドライバを起動しています...")
    try:
        driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    except Exception as e:
        print(f"Chromeドライバの起動に失敗しました。Chromeブラウザがインストールされているか確認してください。詳細: {e}")
        exit(1)
    
    try:
        login_sbi(driver)
        report_text = fetch_reports(driver, target_url)
        
        if report_text:
            summary = summarize_with_claude(report_text)
            
            output_file = "sbi_report_claude_summary.md"
            with open(output_file, "w", encoding="utf-8") as f:
                f.write(summary)
            print(f"\n==========================================")
            print(f"✅ Claude による高度な分析完了！")
            print(f"📄 結果を '{output_file}' に保存しました。")
            print(f"==========================================")
        else:
            print("レポートテキストを抽出できませんでした。")
    finally:
        print("\n全ての処理が完了しました。")
        input("Enterキーを押すとブラウザを閉じます...")
        driver.quit()

if __name__ == "__main__":
    main()
