"""AI 유니버스: 나스닥100 고점 이후 상대강도·EMA 위치·52주 고점 근접도 → results_aiuni/rank.csv, rank.json"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

D = Path(__file__).parent / "results_aiuni"
px = pd.read_csv(D / "px.csv.gz")
info = json.loads((D / "info.json").read_text())
cl = px.pivot(index="date", columns="tk", values="Close").sort_index()
hi = px.pivot(index="date", columns="tk", values="High").sort_index()
dv = (px.Close * px.Volume).groupby(px.tk).apply(lambda s: s.tail(20).median())
ndx = cl["^NDX"].dropna()
last = ndx.index[-1]
pk = ndx.loc[ndx.index >= ndx.index[-250]].idxmax()            # 최근 1년 나스닥100 최고 종가일
ndx_r = ndx[last] / ndx[pk] - 1
spx = cl["^GSPC"].dropna(); spx_r = spx[last] / spx[pk] - 1
sox = cl["^SOX"].dropna(); sox_r = sox[last] / sox[pk] - 1
d20 = ndx.index[-21]; d60 = ndx.index[-61]
print("NDX peak", pk, "last", last, f"NDX {ndx_r:.1%} SPX {spx_r:.1%} SOX {sox_r:.1%}")
rows = []
for t, m in info.items():
    if t not in cl: continue
    c = cl[t].dropna()
    if len(c) < 130 or c.index[-1] != last or pk not in c.index: continue
    e20 = c.ewm(span=20, adjust=False).mean(); e60 = c.ewm(span=60, adjust=False).mean(); e120 = c.ewm(span=120, adjust=False).mean()
    h52 = hi[t].dropna().tail(250).max()
    r = c[last] / c[pk] - 1
    rows.append(dict(tk=t, theme=m["theme"], name=m.get("name"), industry=m.get("industry"), cap_b=round((m.get("cap") or 0) / 1e9, 1),
                     close=round(c[last], 2), r_pk=r, rs=(1 + r) / (1 + ndx_r) - 1,
                     r20=c[last] / c[d20] - 1, r60=c[last] / c[d60] - 1,
                     rs20=(c[last] / c[d20]) / (ndx[last] / ndx[d20]) - 1,
                     dd52=c[last] / h52 - 1, above20=bool(c[last] > e20[last]), above60=bool(c[last] > e60[last]),
                     above120=bool(c[last] > e120[last]),
                     sl60=e60[last] / e60.iloc[-21] - 1, sl20=e20[last] / e20.iloc[-11] - 1,
                     dist20=c[last] / e20[last] - 1, dist60=c[last] / e60[last] - 1,
                     dv_m=round(dv.get(t, np.nan) / 1e6, 0),
                     lowpk=c.loc[pk:].min() / c[pk] - 1))
df = pd.DataFrame(rows)
# 점수: 고점 이후 RS, 최근 20일 RS, 52주 고점 근접, EMA 위치·기울기
df["score"] = (df.rs.rank(pct=True) * 35 + df.rs20.rank(pct=True) * 20 + df.dd52.rank(pct=True) * 20
               + (df.above20.astype(int) + df.above60.astype(int)) * 7.5 + (df.sl60 > 0).astype(int) * 10)
df = df.sort_values("score", ascending=False)
df.to_csv(D / "rank.csv", index=False)
meta = dict(ndx_peak=pk, last=last, ndx_r=ndx_r, spx_r=spx_r, sox_r=sox_r, n=len(df), d20=d20, d60=d60)
(D / "rank_meta.json").write_text(json.dumps(meta, default=str))
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
show = df[["tk", "theme", "cap_b", "r_pk", "rs", "r20", "rs20", "dd52", "above20", "above60", "sl60", "lowpk", "dv_m", "score"]].copy()
for k in ["r_pk", "rs", "r20", "rs20", "dd52", "sl60", "lowpk"]: show[k] = (show[k] * 100).round(1)
print(show.to_string(index=False))
