"""국장 보안 테마: 같은 대장 선별 규칙을 지금에 대입 → results_thm/kr.json"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
D = Path(__file__).parent / "results_thm"
px = pd.read_csv(D / "kr_px.csv.gz", dtype={"tk": str}); px["date"] = pd.to_datetime(px["date"])
M = json.loads((D / "kr_meta.json").read_text())
C = px.pivot(index="date", columns="tk", values="Close").sort_index(); V = px.pivot(index="date", columns="tk", values="Volume").sort_index()
C = C[C.index <= "2026-12-16"]
K = C["^KQ11"].dropna(); LAST = K.index[-1]
E20 = C.ewm(span=20, adjust=False).mean(); E60 = C.ewm(span=60, adjust=False).mean()
pk = K[K.index >= LAST - pd.Timedelta(days=365)].idxmax()
rows = []
for t, m in M.items():
    s = C[t].dropna()
    if s.index[-1] != LAST or pk not in s.index: continue
    w = s[pk:]; e20 = E20[t][w.index]; e60 = E60[t][w.index]
    prior = s[:pk].iloc[:-1]; h252 = s.rolling(252, min_periods=120).max().shift(1)
    nh = w[w > h252[w.index]]
    keep = None
    for n, E in ((20, E20), (60, E60)):
        if not (w < E[t][w.index]).any(): keep = n; break
    dv = float((s * V[t].reindex(s.index)).iloc[-60:].mean() / 1e8)
    rows.append(dict(tk=t, nm=m["name"], cap=None if not m["shares"] else round(s.iloc[-1] * m["shares"] / 1e8),
                     r=float(w.iloc[-1] / w.iloc[0] - 1), rs=float((w.iloc[-1] / w.iloc[0]) / (K[LAST] / K[pk]) - 1),
                     r63=float(s.iloc[-1] / s.iloc[-64] - 1), dv=round(dv, 1), nh=None if nh.empty else str(nh.index[0].date()),
                     ath=bool(s.iloc[-1] >= s.max() * 0.97), near=float(s.iloc[-1] / s.iloc[-252:].max() - 1),
                     sl20=float(E20[t].iloc[-1] / E20[t].iloc[-11] - 1), gap20=float(s.iloc[-1] / E20[t].iloc[-1] - 1),
                     gap60=float(s.iloc[-1] / E60[t].iloc[-1] - 1), a20=float((w >= e20).mean()), b20=int(((w < e20) & (w.shift(1) >= e20.shift(1))).sum()),
                     keep=keep, c=float(s.iloc[-1])))
d = pd.DataFrame(rows)
sc = d.rs.rank() + d.sl20.rank() + d.near.rank(); d["comb"] = sc
pick = {"시가총액 1위": d.loc[d.cap.fillna(0).idxmax(), "nm"], "거래대금 1위": d.loc[d.dv.idxmax(), "nm"], "상대강도 1위": d.loc[d.rs.idxmax(), "nm"],
        "20EMA 기울기 1위": d.loc[d.sl20.idxmax(), "nm"], "최근 3개월 1위": d.loc[d.r63.idxmax(), "nm"], "종합(강도+기울기+고점근접)": d.loc[d.comb.idxmax(), "nm"]}
nh = d.dropna(subset=["nh"]).sort_values("nh")
if len(nh): pick["신고가 먼저"] = nh.iloc[0].nm
kq = dict(peak=str(pk.date()), last=str(LAST.date()), r=float(K[LAST] / K[pk] - 1))
json.dump(dict(kq=kq, rows=d.sort_values("rs", ascending=False).to_dict("records"), pick=pick), open(D / "kr.json", "w"), ensure_ascii=False, default=lambda o: None if o != o else o)
print(kq); print(pick)
print(d.sort_values("rs", ascending=False)[["nm", "cap", "r", "rs", "r63", "dv", "nh", "near", "sl20", "gap20", "a20", "b20", "keep"]].round(3).to_string())
