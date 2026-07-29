import pandas as pd
import os
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("ANTHROPIC_API_KEY")
client = Anthropic(api_key=api_key)
df = pd.read_excel("minkabu_analysis_report.xlsx")

# 複数銘柄を分析
stocks_to_analyze = [6758, 9984, 7203]  # ソニー、ソフトバンク、トヨタ

for code in stocks_to_analyze:
    stock = df[df['銘柄コード'] == code].iloc[0]
    print(f"\n{'='*60}\n{stock['銘柄名']} ({code})\n{'='*60}")
    
    prompt = f"Quick analysis: {stock['銘柄名']} Price:{stock.get('現在値(円)', 'N/A')} ROE:{stock.get('ROE(%)', 'N/A')}% PBR:{stock.get('PBR(倍)', 'N/A')}. Buy or sell? 50 words max."
    
    msg = client.messages.create(model="claude-sonnet-4-20250514", max_tokens=300, messages=[{"role": "user", "content": prompt}])
    print(msg.content[0].text)
