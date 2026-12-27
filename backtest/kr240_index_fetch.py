"""코스피·코스닥 지수 60분봉(최근 730일)을 받아 240분봉으로 묶는다 → results_kr240/index.csv (차트에 같이 띄우는 용도)"""
import pandas as pd
import yfinance as yf
from kr240_fetch import KW, OUT, bars

KW = {k: v for k, v in KW.items() if k not in ("threads", "progress", "group_by")}
fr = []
for t in ("^KS11", "^KQ11"):
    g = bars(yf.Ticker(t).history(**KW)).reset_index().rename(columns={"b": "t"})
    g.insert(0, "tk", t)
    fr.append(g)
    print(t, len(g), g.t.min(), g.t.max())
OUT.mkdir(exist_ok=True)
pd.concat(fr).round(2).to_csv(OUT / "index.csv", index=False)
