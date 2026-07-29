with open("minkabu_app_ai.py", "r", encoding="utf-8") as f:
    content = f.read()

old_code = """code = selected_stock_ai.split(" - ")[0]
                stock_data = df[df['銘柄コード'] == code].iloc[0]"""

new_code = """code = selected_stock_ai.split(" - ")[0]
                code = str(code).strip()
                matching = df[df['銘柄コード'].astype(str) == code]
                if len(matching) == 0:
                    st.error("銘柄 " + code + " が見つかりません")
                    st.stop()
                stock_data = matching.iloc[0].to_dict()"""

if old_code in content:
    content = content.replace(old_code, new_code)
    with open("minkabu_app_ai.py", "w", encoding="utf-8") as f:
        f.write(content)
    print("OK: Fixed line 692")
else:
    print("NG: Target not found")
