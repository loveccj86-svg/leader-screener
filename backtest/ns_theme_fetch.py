"""네이버 금융 테마 분류(테마명 -> 종목코드) 수집 -> results_ns/themes.csv"""
from pathlib import Path
import re, time
import pandas as pd
import requests

OUT = Path(__file__).parent / "results_ns"
OUT.mkdir(exist_ok=True)
H = {"User-Agent": "Mozilla/5.0"}

# 1) 네이버 테마
rows, seen = [], set()
for page in range(1, 15):
    r = requests.get(f"https://finance.naver.com/sise/theme.naver?&page={page}", headers=H, timeout=20)
    r.encoding = "euc-kr"
    found = re.findall(r'sise_group_detail\.naver\?type=theme&(?:amp;)?no=(\d+)"[^>]*>([^<]+)</a>', r.text)
    new = [(n, t) for n, t in found if n not in seen]
    if page == 1:
        print(r.status_code, len(r.text), r.text[:300])
    if not new:
        break
    for no, name in new:
        seen.add(no)
        d = requests.get(f"https://finance.naver.com/sise/sise_group_detail.naver?type=theme&no={no}", headers=H, timeout=20)
        d.encoding = "euc-kr"
        codes = sorted(set(re.findall(r'/item/main\.naver\?code=(\d{6})', d.text)))
        for c in codes:
            rows.append({"theme_no": no, "theme": name.strip(), "code": c})
        time.sleep(0.25)
    print("theme page", page, len(seen), len(rows), flush=True)
pd.DataFrame(rows).to_csv(OUT / "themes.csv", index=False)

