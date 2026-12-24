"""국장 분기 손익 원본 행 비교 (야후 매출총이익 / 영업이익 / 공시 영업이익)"""
import json, sys, time
import yfinance as yf
F = json.load(open("data/fundamentals.json"))
KEEP = ["Total Revenue", "Operating Revenue", "Gross Profit", "Operating Income", "Total Operating Income As Reported",
        "EBIT", "Selling General And Administration", "Operating Expense", "Cost Of Revenue", "Net Income"]
KR = (".KS", ".KQ")
mode = sys.argv[1]
out = {}
for s in [k for k in F if k.endswith(KR) == (mode == "kr_annual")]:
    for _ in range(2):
        try:
            t = yf.Ticker(s)
            d = t.income_stmt if mode == "kr_annual" else t.quarterly_income_stmt
            out[s] = {str(c)[:10]: {r: (None if d.at[r, c] != d.at[r, c] else float(d.at[r, c])) for r in KEEP if r in d.index} for c in d.columns}
            break
        except Exception as e:
            out[s] = {"err": str(e)[:80]}
            time.sleep(3)
    time.sleep(0.3)
json.dump(out, open(f"diag/{mode}.json", "w"))
print(len(out), sum("err" in v for v in out.values()))
# 미장 재실행
