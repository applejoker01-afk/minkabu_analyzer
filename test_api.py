from dotenv import load_dotenv
import os
from anthropic import Anthropic

load_dotenv()
api_key = os.getenv('ANTHROPIC_API_KEY')

if api_key:
    client = Anthropic(api_key=api_key)
    msg = client.messages.create(
        model='claude-sonnet-4-20250514',
        max_tokens=500,
        messages=[{'role': 'user', 'content': 'ソニーグループを分析。ROE20.5%、PBR2.45倍。買いか売りか100字以内。'}]
    )
    print(msg.content[0].text)
else:
    print('ERROR: API key not found')
