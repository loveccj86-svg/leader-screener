"""미국 연도별 명단 종목의 2008년 이전 최고가 (GitHub Actions 전용).

usl_fetch.py 자료가 2008년부터라 그 전 고점을 모르면 "역사적 신고가"를 잘못 판정한다.
results_usl/pre2008.txt 종목의 상장~2007년 말 수정주가 최고가만 받아 pre2008_high.csv(t,first,high)로 남긴다. 40개마다 25초 쉼.
"""
import time
from pathlib import Path

import pandas as pd
import yfinance as yf

OUT = Path(__file__).parent / "results_usl"
left = (OUT / "pre2008.txt").read_text().split()
rows = []
for k in range(2):
    for i in range(0, len(left), 40):
        part = left[i:i + 40]
        d = yf.download(part, start="1970-01-01", end="2008-06-01", auto_adjust=True, group_by="ticker", threads=2, progress=False)
        for t in part:
            try:
                x = d[t].dropna(subset=["Close"])
            except KeyError:
                continue
            if x.empty:
                continue
            p = x[x.index < "2008-01-01"]
            ref = x[x.index >= "2008-01-01"]
            rows.append((t, str(x.index[0].date()), float(p.High.max()) if len(p) else 0.0, float(ref.Close.iloc[0]) if len(ref) else None, str(ref.index[0].date()) if len(ref) else None))
        time.sleep(25)
    left = [t for t in left if t not in {r[0] for r in rows}]
pd.DataFrame(rows, columns="t first high ref_close ref_date".split()).to_csv(OUT / "pre2008_high.csv", index=False)
print("받음", len(rows), "못 받음", left)
