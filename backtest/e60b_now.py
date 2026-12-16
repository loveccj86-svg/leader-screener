"""지금 60선 첫 이탈 대기 목록: 미장 테마 상위4 묶음 + 국장 보안 → results_thm/e60b_now.json"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
D = Path(__file__).parent / "results_thm"


def state(g):
    c, h, l = g.Close.values, g.High.values, g.Low.values
    e = g.Close.ewm(span=60, adjust=False).mean().values
    hh = pd.Series(h).rolling(250, min_periods=120).max().shift(1).values
    last = None; n = 0
    for k in range(1, len(c)):
        if h[k] > hh[k]: last = k; n = 0
        elif last is not None and c[k - 1] > e[k - 1] and l[k] <= e[k - 1]: n += 1
    k = len(c) - 1
    return dict(c=float(c[k]), e60=float(e[k]), gap=float(c[k] / e[k] - 1), sl=float(e[k] / e[k - 20] - 1),
                ds=None if last is None else int(k - last), dd=float(c[k] / h[last] - 1) if last is not None else None, n=n,
                armed=last is not None and k - last <= 250)


px = pd.read_csv(D / "px.csv.gz"); px = px[px.date <= "2026-12-15"]; px["date"] = pd.to_datetime(px["date"])
M = json.loads((D / "meta.json").read_text())
C = px.pivot(index="date", columns="tk", values="Close").sort_index(); nd = C["^NDX"]
r = C.iloc[-1] / C.iloc[-127] - 1; rn = nd.iloc[-1] / nd.iloc[-127] - 1
us = []
for th, v in M["themes"].items():
    ts = [t for t in v["tk"] if t in C.columns and r.get(t) == r.get(t)]
    top = sorted(ts, key=lambda t: -r[t])[:4]
    for i, t in enumerate(top):
        if r[t] <= rn: continue
        g = px[px.tk == t].set_index("date").sort_index()
        us.append(dict(tk=t, th=th, rk=i + 1, r126=float(r[t]), **state(g)))
kp = pd.read_csv(D / "kr_px.csv.gz", dtype={"tk": str}); kp["date"] = pd.to_datetime(kp["date"])
km = json.loads((D / "kr_meta.json").read_text())
kr = []
for code, m in km.items():
    g = kp[kp.tk == code].set_index("date").sort_index()
    if len(g) < 300: continue
    kr.append(dict(tk=code, nm=m["name"], r126=float(g.Close.iloc[-1] / g.Close.iloc[-127] - 1), **state(g)))
json.dump(dict(us=us, kr=kr, ndx_r126=float(rn)), open(D / "e60b_now.json", "w"), ensure_ascii=False)
u = pd.DataFrame(us); print(u[u.armed].sort_values("gap")[["tk", "th", "rk", "gap", "sl", "ds", "n"]].head(15).round(3).to_string())
k = pd.DataFrame(kr); print(k.sort_values("gap")[["nm", "gap", "sl", "ds", "n", "armed"]].round(3).to_string())
