import pandas as pd
import os
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("ANTHROPIC_API_KEY")
client = Anthropic(api_key=api_key)
df = pd.read_excel("minkabu_analysis_report.xlsx")

# ソニーグループ(6758)を自動選択
stock = df[df['銘柄コード'] == 6758].iloc[0]

print("="*60)
print(f"Analyzing: {stock['銘柄名']} ({stock['銘柄コード']})")
print("="*60)

prompt = f"Analyze stock: {stock['銘柄名']}({stock['銘柄コード']}) Price:{stock.get('現在値(円)', 'N/A')} ROE:{stock.get('ROE(%)', 'N/A')}% PBR:{stock.get('PBR(倍)', 'N/A')}. Buy or sell? 150 words."

print("\nAnalyzing with Claude...")
msg = client.messages.create(model="claude-sonnet-4-20250514", max_tokens=500, messages=[{"role": "user", "content": prompt}])

print("\nResult:")
print("="*60)
print(msg.content[0].text)
print("="*60)
