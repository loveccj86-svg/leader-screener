"""차트 페이지용 데이터: index.json(구간 목록) + data/c{NN}.json(10구간씩 일봉·선·신호)"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
from pl_signals import OUT, load, indicators
DST = Path(sys.argv[1])
L, px, sh = load()
S = pd.read_csv(OUT / "pl_signals.csv.gz")
S["cost"] = S.m.map({"KR": 0.0023, "US": 0.001})
dd = S.cond.isin(["DD50", "DD55"])
S["ret"] = np.where(dd, np.where(S.up60 >= .2, .2, S.c60), np.where(S.up20 >= .1, .1, S.c20)) - S.cost
meta = pd.read_csv(OUT / "pl_meta.csv").set_index("ep")
G = {t: g for t, g in px.groupby("ticker")}
cls = S.groupby("ep").cls.first()
def rnd(a, p):
    return [None if (x != x) else float(f"{x:.{p}g}") for x in a]
index, chunk, ci = [], {}, 0
eps = [e for e in range(len(L)) if e in meta.index]
for j, e in enumerate(eps):
    ep = L[e]; mt = meta.loc[e]
    d = indicators(G[ep["tk"]], ep["m"] == "US")
    a, b = max(0, int(mt.i0) - 60), int(mt.end)
    w = d.iloc[a:b + 1]
    sg = S[S.ep == e]
    sig = [[r.date, r.cond, int(r.n), round(float(r.entry), 4), None if r.ret != r.ret else round(float(r.ret), 4),
            None if r.up20 != r.up20 else round(float(r.up20), 4)] for r in sg.itertuples()]
    chunk[str(e)] = dict(t=w.Date.dt.strftime("%Y-%m-%d").tolist(), o=rnd(w.Open, 5), h=rnd(w.High, 5), l=rnd(w.Low, 5),
                         c=rnd(w.Close, 5), v=rnd(w.Volume, 3), env10=rnd(w.env10, 5), env20=rnd(w.env20, 5),
                         kj=rnd(w.kj, 5), ema20=rnd(w.ema20, 5), ema240=rnd(w.ema240, 5), s=sig)
    fl = sg[sg.n == 1]
    index.append(dict(ep=e, f=ci, m=ep["m"], tk=ep["tk"], code=ep["code"], name=ep["name"], cycle=ep["cycle"],
                      theme=ep.get("theme") or "", trough=ep["trough"], peak=ep["peak"], mult=ep["mult"], rel=ep["rel"],
                      rep=ep["rep"], cls=cls.get(e, ""), nsig=int(len(sg)), nfirst=int(len(fl)),
                      win1=None if fl.ret.notna().sum() == 0 else round(float((fl.ret > 0).mean()), 3)))
    if len(chunk) == 10 or j == len(eps) - 1:
        (DST / "data" / f"c{ci:02d}.json").write_text(json.dumps(chunk, ensure_ascii=False, separators=(",", ":")))
        chunk = {}; ci += 1
(DST / "data" / "index.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")))
print(len(index), ci)
