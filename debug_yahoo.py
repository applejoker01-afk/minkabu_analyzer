import requests
import re
from bs4 import BeautifulSoup

url = "https://finance.yahoo.co.jp/quote/6758.T"
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36'
}

res = requests.get(url, headers=headers)
html = res.text

print("==== HTML DEBUG ====")
# PER
per_matches = re.findall(r'PER（会社予想）.{0,50}?(\d+(?:\.\d+)?)倍', html)
print("PER (from HTML regex):", per_matches)

# Using soup
soup = BeautifulSoup(html, "html.parser")
text = soup.get_text(separator='')
print("PER (from text regex):", re.findall(r'PER（会社予想）.{0,50}?(\d+(?:\.\d+)?)倍', text))

# 買いたい
print("買いたい (from text):", re.findall(r'買いたい.{0,20}?(\d+)%', text))
print("売りたい (from text):", re.findall(r'売りたい.{0,20}?(\d+)%', text))

# Check inner html of tags containing 買いたい
for el in soup.find_all(string=re.compile("買いたい")):
    parent = el.parent.parent.parent
    print("PARENT HTML around 買いたい:", parent.encode('utf-8')[:200])

