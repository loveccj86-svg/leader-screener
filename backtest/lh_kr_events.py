"""국내 직전 주도주 -50% 이벤트 (lh_analyze 와 같은 정의, 지수 = 코스피).

데이터: results_b4/pxL_*.parquet (현재 상장 2,661종목, 2009-01~2026-12-08, yfinance 수정주가).
주도주: 고점일 직전 60일 평균 거래대금 상위 30위 + 직전 1년 순위 중앙값 60위 안 + 1년 수익률이 코스피보다 +30%p 이상.
개별/시장: 고점~-50% 터치 사이 코스피 최대 낙폭 -20% 이내면 개별.
"""
from pathlib import Path
import numpy as np
import pandas as pd

B = Path(__file__).parent
R = B / "results_lh"
px = pd.concat([pd.read_parquet(B / f"results_b4/pxL_{j}.parquet", columns=["code", "date", "o", "h", "l", "c", "v"]) for j in range(10)])
px = px[(px.c > 0) & (px.v > 0)].sort_values(["code", "date"])
ix = pd.read_parquet(B / "results_b4/idx.parquet")
ks = ix[ix.tk == "^KS11"].set_index("date").Close.sort_index()
meta = pd.read_csv(B / "results_b4/meta.csv", dtype={"code": str}).set_index("code")
px["dv"] = px.c * px.v
px["dv60"] = px.groupby("code")["dv"].transform(lambda s: s.rolling(60, min_periods=40).mean())
px["rk"] = px.groupby("date")["dv60"].rank(ascending=False, method="min")
px["rk_med"] = px.groupby("code")["rk"].transform(lambda s: s.rolling(252, min_periods=120).median())
rows = []
for t, g in px.groupby("code"):
    g = g.reset_index(drop=True)
    c = g.c.values; d = g.date.values
    if len(g) < 300:
        continue
    i = 0; ath, ath_i = c[0], 0; armed = True
    while i < len(g):
        if c[i] > ath:
            ath, ath_i = c[i], i; armed = True
        if armed and c[i] <= ath * 0.5 and ath_i >= 252:
            e = i; end = e; lim = min(len(g), e + 1260)
            while end < lim and c[end] < ath:
                end += 1
            seg = c[e:end] if end > e else c[e:e + 1]
            b = e + int(np.argmin(seg))
            pk_d = pd.Timestamp(d[ath_i])
            r252 = c[ath_i] / c[ath_i - 252] - 1
            s0 = ks.asof(pd.Timestamp(d[ath_i - 252])); s1 = ks.asof(pk_d)
            sw = ks[(ks.index >= pk_d) & (ks.index <= pd.Timestamp(d[e]))]
            dd = float((sw / sw.cummax() - 1).min()) if len(sw) else np.nan
            rows.append(dict(t=t, name=meta.name.get(t, t), market=meta.market.get(t, ""), peak_d=str(pk_d.date()), peak=float(ath),
                             e_d=str(pd.Timestamp(d[e]).date()), bot_d=str(pd.Timestamp(d[b]).date()), bot_pct=round(c[b] / ath - 1, 4),
                             rs=round(r252 - (s1 / s0 - 1), 3), rk=g.rk.iloc[ath_i], rk_med=g.rk_med.iloc[ath_i], spx_dd=round(dd, 4),
                             kind="개별" if dd > -0.20 else "시장", ongoing=bool(end >= len(g) and len(g) - e < 1260),
                             i_pk=ath_i, i_e=e, i_b=b))
            armed = False; i = max(end, e + 1); continue
        i += 1
ev = pd.DataFrame(rows)
ev["leader"] = (ev.rk <= 30) & (ev.rk_med <= 60) & (ev.rs >= 0.30)
ev.to_csv(R / "kr_events_top30.csv", index=False)
L = ev[ev.leader]
print("all", len(ev), "leaders", len(L), L.groupby(["kind", "ongoing"]).size().to_dict())
print("bot med (done)", L[~L.ongoing].groupby("kind").bot_pct.median().round(3).to_dict())
