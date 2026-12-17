"""네이버 증권 테마 분류(테마명 -> 종목코드) 수집 -> results_ns/themes.csv
모바일 API(m.stock.naver.com/api) 사용. 실패하면 응답 일부를 로그에 남김."""
from pathlib import Path
import time, json
import pandas as pd
import requests

OUT = Path(__file__).parent / "results_ns"
OUT.mkdir(exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)", "Referer": "https://m.stock.naver.com/"}


def get(u):
    r = requests.get(u, headers=H, timeout=20)
    try:
        return r.json()
    except Exception:
        print("non-json", u, r.status_code, r.text[:300])
        return None


themes = []
for page in range(1, 20):
    j = get(f"https://m.stock.naver.com/api/stocks/theme?page={page}&pageSize=100")
    if page == 1:
        print(json.dumps(j, ensure_ascii=False)[:800])
    if not j:
        break
    lst = j.get("groups") or j.get("themes") or j.get("result") or (j if isinstance(j, list) else [])
    if not lst:
        break
    themes += lst
    if len(lst) < 100:
        break
print("themes", len(themes))
rows = []
for t in themes:
    no = t.get("no") or t.get("themeNo") or t.get("id")
    name = t.get("name") or t.get("themeName")
    for page in range(1, 6):
        j = get(f"https://m.stock.naver.com/api/stocks/theme/{no}?page={page}&pageSize=100")
        if not j:
            break
        st = j.get("stocks") or j.get("result") or []
        if not rows and page == 1:
            print(json.dumps(j, ensure_ascii=False)[:600])
        for s in st:
            c = s.get("itemCode") or s.get("code") or s.get("reutersCode")
            if c:
                rows.append({"theme_no": no, "theme": name, "code": str(c)[:6]})
        if len(st) < 100:
            break
        time.sleep(0.1)
    time.sleep(0.15)
print("rows", len(rows))
pd.DataFrame(rows).to_csv(OUT / "themes.csv", index=False)
