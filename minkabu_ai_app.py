import pandas as pd
import os
from anthropic import Anthropic
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()
api_key = os.getenv("ANTHROPIC_API_KEY")

if not api_key:
    print("ERROR: ANTHROPIC_API_KEY not found in .env")
    exit()

client = Anthropic(api_key=api_key)
df = pd.read_excel("minkabu_analysis_report.xlsx")

def single_stock_analysis(code):
    """単一銘柄分析"""
    stock = df[df['銘柄コード'] == code].iloc[0]
    print(f"\n[{stock['銘柄名']}] ({code})")
    print(f"Price: {stock.get('現在値(円)', 'N/A'):,.0f} JPY | ROE: {stock.get('ROE(%)', 'N/A')}% | PBR: {stock.get('PBR(倍)', 'N/A')}")
    print("-" * 70)
    
    prompt = f"Analyze: {stock['銘柄名']} (ROE:{stock.get('ROE(%)', 'N/A')}%, PBR:{stock.get('PBR(倍)', 'N/A')}). Buy/hold/sell in 100 words."
    msg = client.messages.create(model="claude-sonnet-4-20250514", max_tokens=400, messages=[{"role": "user", "content": prompt}])
    print(msg.content[0].text)

def batch_analysis(codes):
    """複数銘柄分析"""
    results = []
    for code in codes:
        stock = df[df['銘柄コード'] == code].iloc[0]
        print(f"\nAnalyzing: {stock['銘柄名']}...", end=" ")
        
        prompt = f"Quick: {stock['銘柄名']} (ROE:{stock.get('ROE(%)', 'N/A')}%, PBR:{stock.get('PBR(倍)', 'N/A')}). Buy/hold/sell in 50 words."
        msg = client.messages.create(model="claude-sonnet-4-20250514", max_tokens=200, messages=[{"role": "user", "content": prompt}])
        print("Done")
        results.append((stock['銘柄名'], code, msg.content[0].text))
    
    return results

def save_report(results, filename="ai_analysis_report.txt"):
    """レポート保存"""
    with open(filename, "w", encoding="utf-8") as f:
        f.write("AI Stock Analysis Report\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
        f.write("="*70 + "\n\n")
        for name, code, analysis in results:
            f.write(f"[{name}] ({code})\n{analysis}\n\n")
    print(f"\nReport saved: {filename}")

def show_menu():
    """メインメニュー"""
    print("\n" + "="*70)
    print("AI Stock Analysis Tool - Main Menu")
    print("="*70)
    print("1. Single Stock Analysis")
    print("2. Batch Analysis (Top 5)")
    print("3. Custom Batch Analysis")
    print("4. Show Stock List")
    print("5. Exit")
    print("="*70)
    return input("\nSelect option (1-5): ")

def main():
    print("\n" + "="*70)
    print("AI Stock Analysis Tool - Claude Version")
    print("="*70)
    print(f"Loaded: {len(df)} stocks")
    
    while True:
        choice = show_menu()
        
        if choice == "1":
            print("\nStock List (top 15):")
            for i, (_, stock) in enumerate(df.head(15).iterrows()):
                print(f"{i}: {stock['銘柄コード']} - {stock['銘柄名']}")
            try:
                idx = int(input("\nEnter stock number: "))
                code = df.iloc[idx]['銘柄コード']
                single_stock_analysis(code)
            except:
                print("Invalid input")
        
        elif choice == "2":
            codes = [6758, 9984, 7203, 7974, 6501]
            results = batch_analysis(codes)
            save_report(results)
        
        elif choice == "3":
            codes_str = input("Enter codes (comma-separated): ")
            codes = [int(c.strip()) for c in codes_str.split(",")]
            results = batch_analysis(codes)
            save_report(results)
        
        elif choice == "4":
            print("\nAll Stocks:")
            for i, (_, stock) in enumerate(df.iterrows()):
                print(f"{i}: {stock['銘柄コード']} - {stock['銘柄名']}")
        
        elif choice == "5":
            print("\nThank you!")
            break
        
        else:
            print("Invalid option")

if __name__ == "__main__":
    main()
