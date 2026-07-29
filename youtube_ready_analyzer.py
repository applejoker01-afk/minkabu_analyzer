import pandas as pd
import os
from anthropic import Anthropic
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()
api_key = os.getenv("ANTHROPIC_API_KEY")
client = Anthropic(api_key=api_key)
df = pd.read_excel("minkabu_analysis_report.xlsx")

print("\n" + "="*70)
print("AI Stock Analysis Tool - Claude Version")
print("="*70)
print(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")

stocks_to_analyze = [6758, 9984, 7203, 7974, 6501]
analysis_results = []

for code in stocks_to_analyze:
    stock = df[df['銘柄コード'] == code].iloc[0]
    print(f"\n[{stock['銘柄名']}] ({code})")
    print(f"Price: {stock.get('現在値(円)', 'N/A'):,.0f} JPY")
    print(f"ROE: {stock.get('ROE(%)', 'N/A')}% | PBR: {stock.get('PBR(倍)', 'N/A')}")
    print("-" * 70)
    
    prompt = f"Analyze: {stock['銘柄名']} (ROE:{stock.get('ROE(%)', 'N/A')}%, PBR:{stock.get('PBR(倍)', 'N/A')}). Recommend buy/hold/sell in 80 words."
    
    msg = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}]
    )
    
    analysis = msg.content[0].text
    print(analysis)
    analysis_results.append((stock['銘柄名'], code, analysis))
    print()

print("="*70)
print("Analysis complete! Saving report...\n")

with open("ai_analysis_report.txt", "w", encoding="utf-8") as f:
    f.write("AI Stock Analysis Report\n")
    f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
    f.write("="*70 + "\n\n")
    for name, code, analysis in analysis_results:
        f.write(f"[{name}] ({code})\n{analysis}\n\n")

print("DONE! Report saved: ai_analysis_report.txt")
