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
    from google import genai
except ImportError:
    print("google-genai ライブラリがインストールされていません。")
    print("pip install google-genai selenium webdriver-manager beautifulsoup4 python-dotenv を実行してください。")
    exit(1)

# 環境変数の読み込み
load_dotenv()
SBI_USER_ID = os.environ.get("SBI_USER_ID")
SBI_PASSWORD = os.environ.get("SBI_PASSWORD")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

if not SBI_USER_ID or not SBI_PASSWORD:
    print("エラー: .env ファイルに SBI_USER_ID と SBI_PASSWORD を設定してください。")
    exit(1)

if not GEMINI_API_KEY:
    print("エラー: .env ファイルに GEMINI_API_KEY を設定してください。")
    exit(1)

client = genai.Client(api_key=GEMINI_API_KEY)

def login_sbi(driver):
    print("SBI証券にログイン中...")
    # 新しいログイン専用URL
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
        
        # ログイン失敗（パスワード間違い等で画面遷移していない）場合を検知して一時停止
        if "login.sbisec.co.jp" in driver.current_url:
            print("【手動入力モード】自動ログインに失敗したか、追加の認証が必要です。")
            input("ブラウザで手動ログインを完了させ、トップページ等に移動してからEnterキーを押してください...")
            
        print("ログイン完了。")
    except Exception as e:
        print(f"自動ログインに失敗しました: {e}")
        print("ブラウザを起動したまま待機します。手動でログイン操作を完了させてください。")
        input("【重要】ログインが完了したら、この画面でEnterキーを押してください...")

def fetch_reports(driver, target_url):
    print("レポートページにアクセス中...")
    driver.get(target_url)
    time.sleep(5)  # 読み込み待機
    
    # ページ全体のソースを取得
    soup = BeautifulSoup(driver.page_source, "html.parser")
    
    print("レポートのテキストを抽出中...")
    
    # SBIのレポート一覧ページからテキストを抽出
    # （PDFへのリンクなどもあるため、まずはページ全体から最新トピックのテキストを抽出しLLMに解析させます）
    text_content = soup.get_text(separator='\n', strip=True)
    
    # LLMに渡すテキスト量（トークン制限を考慮し適度に絞る）
    return text_content[:60000]

def summarize_reports(text_content):
    print("Gemini APIを使用してレポートを要約中...")
    prompt = f"""
以下のテキストは、SBI証券のマーケットレポートページ（経済分析・投資戦略レポート、朝イチ情報、国内株式、海外株式、投資入門・NISA、投資信託、外国為替、先物・オプション／CFD、金・銀・プラチナ、SBIラップなど）から抽出された最新のページテキストです。

この情報をくまなく拾い、現在の市場環境と今後の**投資戦略の参考になるような総合的な要約レポート**を作成してください。
カテゴリごとに重要なポイントを整理し、個人投資家がどのように行動すべきかの示唆を含めてください。

【抽出元テキスト】
{text_content}
"""
    try:
        response = client.models.generate_content(
            model='gemini-1.5-flash',
            contents=prompt
        )
        return response.text
    except Exception as e:
        error_msg = f"要約中にエラーが発生しました: {e}"
        print(error_msg)
        return f"要約に失敗しました。\n\n【エラー詳細】\n{e}"

def main():
    target_url = "https://site1.sbisec.co.jp/ETGate/?OutSide=on&getFlg=on&_ControlID=WPLETmgR001Control&_PageID=WPLETmgR001Mdtl30&_ActionID=DefaultAID&_DataStoreID=DSWPLETmgR001Control&burl=search_market&cat1=market&cat2=report&dir=report&file=report_top.html"
    
    options = Options()
    # プロファイル（Cookieやデバイス認証情報）を保存して使い回す設定
    profile_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chrome_profile")
    options.add_argument(f"user-data-dir={profile_dir}")
    
    # 自動テストソフトウェアの警告を消し、Bot検知を回避する設定
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    options.add_argument('--disable-blink-features=AutomationControlled')
    
    # 動作が見えるようにあえてヘッドレスモードは無効にしています。
    # options.add_argument("--headless") 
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
            summary = summarize_reports(report_text)
            
            output_file = "sbi_report_summary.md"
            with open(output_file, "w", encoding="utf-8") as f:
                f.write(summary)
            print(f"\n==========================================")
            print(f"要約完了！結果を '{output_file}' に保存しました。")
            print(f"==========================================")
        else:
            print("レポートテキストを抽出できませんでした。")
    finally:
        print("\n全ての処理が完了しました。")
        input("Enterキーを押すとブラウザを閉じます...")
        driver.quit()

if __name__ == "__main__":
    main()
