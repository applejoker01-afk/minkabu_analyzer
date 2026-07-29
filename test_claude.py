import os
from anthropic import Anthropic

api_key = os.getenv('ANTHROPIC_API_KEY')
client = Anthropic(api_key=api_key)

# テスト用銘柄データ
stock_data = {
    '銘柄名': 'ソニーグループ',
    '銘柄コード': '6758',
    '現在値(円)': 3372,
    'ROE(%)': 20.5,
    'PBR(倍)': 2.45,
}

prompt = f"ソニーグループ(6758)を分析してください。現在値¥3372、ROE20.5%、PBR2.45倍です。買い推奨か売り推奨か、簡潔に教えてください。100文字以内で。"

print("🤖 Claude がレポート生成中...\n")

message = client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=500,
    messages=[{"role": "user", "content": prompt}]
)

print("=" * 60)
print("【ソニーグループ(6758) 分析結果】")
print("=" * 60)
print(message.content[0].text)
print("=" * 60)
