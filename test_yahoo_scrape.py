import requests
from bs4 import BeautifulSoup
import re

url = "https://finance.yahoo.co.jp/quote/6758.T"
headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
res = requests.get(url, headers=headers)
soup = BeautifulSoup(res.text, 'html.parser')

# Find PER and PBR
per = None
pbr = None
for el in soup.find_all('span'):
    text = el.get_text()
    if '倍' in text:
        if 'PER' in el.parent.get_text():
            per = text
        if 'PBR' in el.parent.get_text():
            pbr = text

print(f"PER: {per}, PBR: {pbr}")

# Find Everyone's Evaluation (みんなの評価)
# It's usually in a specific section. Let's look for "買いたい" and get the nearby percentages.
buy_pct = None
sell_pct = None
for el in soup.find_all('span'):
    if '買いたい' in el.get_text():
        # Look for percentage around here
        parent = el.parent.parent
        pcts = re.findall(r'(\d+)%', parent.get_text())
        if pcts:
             pass

print("Looking for percentage text in the whole HTML...")
for match in re.findall(r'(\w+たい)\s*(\d+)%', soup.get_text()):
    print(match)
