"""봇4 연속하락(3·4·5 분할, 멈춘날 절반, 저가이탈/평단청산) — 역사적 신고가 × 대장주 필터."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from b4_engine import simulate, stats
from b4_run import episodes, arrays
from b4_alt import load

px = pd.concat([pd.read_parquet(Path(__file__).parent / f"results_b4/pxL_{j}.parquet") for j in range(10)]).sort_values(["code", "date"]); meta = pd.read_csv(Path(__file__).parent / "results_b4/meta.csv", dtype={"code": str})
first = dict(zip(meta.code, pd.to_datetime(meta.first_date)))
px["amt"] = px.v * (px.h + px.l + px.c) / 3 / 1e8
px["arank"] = px.groupby("date").amt.rank(ascending=False)
px["r60"] = px.groupby("code").c.pct_change(60)
px["rs_pct"] = px.groupby("date").r60.rank(pct=True)
pc = px.groupby("code").c.shift()
px["isbase"] = (px.h / pc >= 1.15) & (px.h / px.l >= 1.15) & (px.c / px.o >= 1.10) & (px.amt >= 500)
# 그날 기준봉 중 거래대금 1위 = 그날의 대장
bb = px[px.isbase]
px["day_lead"] = False
px.loc[bb.groupby("date").amt.idxmax().values, "day_lead"] = True
ep = episodes(px[["code", "date", "o", "h", "l", "c", "v"]], "C", 500, date_from="2010-01-01", ath_ok=False)
ep = ep[[pd.Timestamp(d) - first.get(c, pd.Timestamp("2000-01-01")) >= pd.Timedelta(days=180) for c, d in zip(ep.code, ep.base_date)]]
G = arrays(px[px.code.isin(ep.code)])
X = {c: x.reset_index(drop=True) for c, x in px[px.code.isin(ep.code)].groupby("code")}
rows = []
for _, e in ep.iterrows():
    x = X[e.code]; b = int(e.base_i); s = int(e.s)
    peak = x.h[b:s].max()
    a = G[e.code]
    r0 = simulate(a["o"], a["h"], a["l"], a["c"], s, entries=(3, 4, 5))
    r1 = simulate(a["o"], a["h"], a["l"], a["c"], s, entries=(3, 4, 5), be=0.0)
    if not r0:
        continue
    rows.append(dict(code=e.code, base=e.base_date, d3=e.d3_date, yr=e.d3_date[:4],
                     ath=bool(peak >= x.athp[b]), arank=x.arank[b], rs=x.rs_pct[b], day_lead=bool(x.day_lead[b]),
                     amt=x.amt[b], ret=r0["ret"], ret_be=r1["ret"]))
D = pd.DataFrame(rows); D.to_csv(Path(__file__).parent / "results_b4/leader_eps.csv", index=False)
def S(m, col="ret"):
    y = D.loc[m, col]; s = stats(y)
    yp = D[m].groupby("yr")[col].apply(lambda r: r[r > 0].sum() / max(-r[r <= 0].sum(), 1e-9))
    return dict(n=s["n"], win=round(s["win"], 3), avg=round(s["avg"], 4), al=round(s["al"], 4), pf=round(s["pf"], 2), p5=round(np.percentile(y, 5), 3), yrs=f"{(yp>1).sum()}/{len(yp)}")
F = {"전체": D.ath | ~D.ath, "역사적 신고가": D.ath,
     "거래대금 시장 10위 이내": D.arank <= 10, "거래대금 시장 30위 이내": D.arank <= 30,
     "그날 기준봉 중 거래대금 1위(대장)": D.day_lead, "60일 상대강도 상위 5%": D.rs >= 0.95,
     "ATH + 거래대금 10위": D.ath & (D.arank <= 10), "ATH + 거래대금 30위": D.ath & (D.arank <= 30),
     "ATH + 그날 대장": D.ath & D.day_lead, "ATH + 상대강도 상위 5%": D.ath & (D.rs >= 0.95),
     "ATH + (10위 or 대장)": D.ath & ((D.arank <= 10) | D.day_lead)}
out = []
for k, m in F.items():
    out.append({"필터": k, **{f"{a}": b for a, b in S(m).items()}, **{f"BE_{a}": b for a, b in S(m, "ret_be").items() if a in ("win", "avg", "pf")}})
print(pd.DataFrame(out).to_string())
