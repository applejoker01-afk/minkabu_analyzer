import re

# minkabu_app_ai.py を読み込み
with open("minkabu_app_ai.py", "r", encoding="utf-8") as f:
    content = f.read()

# パターン1: 個別銘柄分析タブの修正（行 691-692 付近）
pattern1 = r"code = selected_stock\.split\(\s*\"\s*-\s*\"\s*\)\[0\]\s*\n\s*stock_data = df\[df\['驫俶氛繧ｳ繝ｼ繝・'\]\s*==\s*code\]\.iloc\[0\]"
replacement1 = """code = selected_stock.split(" - ")[0]
        code = str(code).strip()
        matching = df[df['驫俶氛繧ｳ繝ｼ繝・'].astype(str) == code]
        if len(matching) == 0:
            st.error("Error: Stock not found")
            st.stop()
        stock_data = matching.iloc[0]"""

content = re.sub(pattern1, replacement1, content)

# パターン2: AI分析タブの修正（行 786-792 付近）
pattern2 = r"code = selected_stock_ai\.split\(\s*\"\s*-\s*\"\s*\)\[0\]\s*\n\s*code = str\(code\)\.strip\(\)\s*\n\s*matching = df\[df\['驫俶氛繧ｳ繝ｼ繝・'\]\.astype\(str\)\s*==\s*code\]\s*\n\s*if len\(matching\)\s*==\s*0:\s*\n\s*st\.error\(\""
replacement2 = """code = selected_stock_ai.split(" - ")[0]
                code = str(code).strip()
                matching = df[df['驫俶氛繧ｳ繝ｼ繝・'].astype(str) == code]
                if len(matching) == 0:
                    st.error(\""""

content = re.sub(pattern2, replacement2, content)

# ファイルに書き込み
with open("minkabu_app_ai.py", "w", encoding="utf-8") as f:
    f.write(content)

print("Fixed!")
