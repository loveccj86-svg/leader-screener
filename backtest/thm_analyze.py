"""지수 약세 구간에 업종 전체가 강했던 테마(2010~) + 이후 지속성 → results_thm/*.json, *.csv
구간 A: 나스닥100 조정(역사적 고점 대비 -10% 이상). 고점→관찰일(처음 -10% 닿은 날, 최소 20거래일) 강도로 '강한 테마'를 고르고,
        관찰일→바닥(버텼나), 바닥→+3/6/12개월(다음 상승장 주도) 을 본다.
구간 B: 나스닥100 분기 수익률 ≤ +2% 인 분기. 분기 강도로 고르고 분기 말 이후 3/6/12개월을 본다.
EMA20(Jin의 21선)·EMA60 = 종가 지수이동평균."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

D = Path(__file__).parent / "results_thm"
END = "2026-12-15"  # 마지막 완성 일봉
px = pd.read_csv(D / "px.csv.gz"); px = px[px.date <= END]  # 수집일 장중 봉 제외
M = json.loads((D / "meta.json").read_text())
cl = px.pivot(index="date", columns="tk", values="Close").sort_index()
cl.index = pd.to_datetime(cl.index)
cl = cl[cl.index >= "2008-06-01"]
vol = px.pivot(index="date", columns="tk", values="Volume").sort_index(); vol.index = pd.to_datetime(vol.index)
dv = (cl * vol.reindex_like(cl)).rolling(60, min_periods=20).mean()
E20 = cl.ewm(span=20, adjust=False).mean(); E60 = cl.ewm(span=60, adjust=False).mean()
E120 = cl.ewm(span=120, adjust=False).mean(); E200 = cl.ewm(span=200, adjust=False).mean()
EMAS = [(20, E20), (60, E60), (120, E120), (200, E200)]
NDX = cl["^NDX"].dropna(); SPX = cl["^GSPC"].dropna()
DATES = NDX.index
TH = {k: [t for t in v["tk"] if t in cl.columns] for k, v in M["themes"].items()}
TYPE = {"방어": "유틸리티 필수소비재 리츠 대형제약 헬스케어서비스 보험 금·금광 통신·미디어".split(),
        "경기·가치": "에너지 은행 증권·거래소 소재·화학 산업기계·전력기기 운송·항공 주택건설 소비재·리테일 방산·항공우주".split()}
def ttype(th):
    for k, v in TYPE.items():
        if th in v: return k
    return "성장"
LAST = DATES[-1]


def ix(d):  # 그 날짜 이후 첫 거래일 위치
    return int(DATES.searchsorted(pd.Timestamp(d)))


def ret(t, a, b):
    s = cl[t]
    va, vb = s.get(a, np.nan), s.get(b, np.nan)
    return vb / va - 1 if va == va and vb == vb and va > 0 else np.nan


def theme_stats(th, a, b):
    """구성종목 수익률·지수 대비·폭(지수보다 강한 비율)"""
    rn = NDX[b] / NDX[a] - 1
    rs = [ret(t, a, b) for t in TH[th]]
    rs = [r for r in rs if r == r]
    if len(rs) < 4: return None
    ex = [(1 + r) / (1 + rn) - 1 for r in rs]
    return dict(n=len(rs), med=float(np.median(rs)), ex=float(np.median(ex)), br=float(np.mean([e > 0 for e in ex])),
                up=float(np.mean([r > 0 for r in rs])), ndx=float(rn))


def fwd(th, a, k):
    j = ix(a) + k
    if j >= len(DATES): return None
    s = theme_stats(th, a, DATES[j]); return None if s is None else s["ex"]


def rank_next(a, k):
    """a 이후 k거래일 테마 순위(지수 대비 중앙값)"""
    j = ix(a) + k
    if j >= len(DATES): return {}
    xs = {th: (theme_stats(th, a, DATES[j]) or {}).get("ex", np.nan) for th in TH}
    order = sorted([t for t in xs if xs[t] == xs[t]], key=lambda t: -xs[t])
    return {t: i + 1 for i, t in enumerate(order)}


def leader_feat(t, a, b):
    """대장주 기술 특성: 구간 [a,b]"""
    s = cl[t].dropna(); e20 = E20[t]; e60 = E60[t]
    w = s[(s.index >= a) & (s.index <= b)]
    if len(w) < 5: return None
    prior = s[s.index < a]
    ath_prior = prior.max() if len(prior) else np.nan
    hi52 = prior.iloc[-252:].max() if len(prior) else np.nan
    below20 = (w < e20[w.index]); below60 = (w < e60[w.index])
    br20 = int(((~below20.shift(1, fill_value=False)) & below20).sum())
    br60 = int(((~below60.shift(1, fill_value=False)) & below60).sum())
    # 구간 이후 첫 60선 이탈
    aft = s[s.index > b]; first60 = None; ret60 = None
    if len(aft):
        bb = aft < e60[aft.index]
        if bb.any():
            d = bb.idxmax(); first60 = d.strftime("%Y-%m-%d"); ret60 = float(s[d] / s[b] - 1)
    fb = s[s.index > b]
    def fr(k):
        j = ix(b) + k
        if j >= len(DATES): return None
        d = DATES[j]
        if d not in s.index: return None
        return float((s[d] / s[b]) / (NDX[d] / NDX[b]) - 1)
    keep = None  # 종가로 한 번도 깨지 않은 가장 짧은 EMA
    for n, E in EMAS:
        if not (w < E[t][w.index]).any(): keep = n; break
    # 지수가 빠지는 날만 모았을 때(나스닥100 고점 대비 -5% 아래인 날) 20EMA 위 비율
    nd = NDX[w.index] / NDX[:a].max() - 1 if len(NDX[:a]) else NDX[w.index] * 0
    wd = w[nd <= -0.05]
    a20_dn = float((wd >= e20[wd.index]).mean()) if len(wd) else None
    first20_in = None
    if below20.any(): first20_in = below20.idxmax().strftime("%Y-%m-%d")
    return dict(tk=t, r=float(w.iloc[-1] / w.iloc[0] - 1), keep=keep, a20_dn=a20_dn,
                ath=bool(w.max() > ath_prior) if ath_prior == ath_prior else None,
                hi52=bool(w.max() > hi52) if hi52 == hi52 else None,
                a20=float(1 - below20.mean()), a60=float(1 - below60.mean()), br20=br20, br60=br60,
                first20=first20_in, sl60=float(e60[b] / e60[e60.index[max(0, e60.index.get_loc(b) - 20)]] - 1),
                gap20=float(s[b] / e20[b] - 1), dd=float(w.iloc[-1] / w.max() - 1),
                first60_after=first60, r_to60=ret60, f63=fr(63), f126=fr(126), f252=fr(252))


def pick_leader(th, a, b):
    best, bt = -9, None
    for t in TH[th]:
        r = ret(t, a, b)
        if r != r: continue
        if dv[t].get(a, np.nan) != dv[t].get(a, np.nan) or dv[t][a] < 2e7: continue  # 하루 거래대금 2천만 달러 이상
        if r > best: best, bt = r, t
    return bt


def series(th, a, lead, pre=60, post=320):
    i0 = ix(a); i1, i2 = max(0, i0 - pre), min(len(DATES) - 1, i0 + post)
    dd = DATES[i1:i2 + 1]
    mem = [t for t in TH[th] if cl[t].get(a, np.nan) == cl[t].get(a, np.nan)]
    bk = (cl.loc[dd, mem] / cl.loc[a, mem]).mean(axis=1) * 100
    out = {"x": i1 - i0, "ndx": [round(v, 1) for v in NDX[dd] / NDX[a] * 100],
           "th": [None if v != v else round(v, 1) for v in bk]}
    if lead:
        ls = cl.loc[dd, lead] / cl.loc[a, lead] * 100
        out["ld"] = [None if v != v else round(v, 1) for v in ls]
    return out


# ---------- 구간 A: 조정 에피소드 ----------
def episodes():
    s = NDX[NDX.index >= "2009-06-01"]
    hi = s.cummax(); dd = s / hi - 1
    eps, i = [], 0
    vals = s.values; idx = s.index
    while i < len(s):
        if dd.iloc[i] <= -0.10:
            # 고점
            p = idx[:i + 1][vals[:i + 1] == hi.iloc[i]][-1]
            o = idx[i]
            j = i
            while j < len(s) and vals[j] < hi.iloc[i]: j += 1
            rec = idx[j] if j < len(s) else None
            seg = s[(s.index >= o) & (s.index < (rec or LAST + pd.Timedelta(days=1)))]
            t = seg.idxmin()
            eps.append(dict(peak=p, obs=o, trough=t, rec=rec, mdd=float(s[t] / s[p] - 1), dd_obs=float(s[o] / s[p] - 1)))
            i = j + 1
        else:
            i += 1
    return [e for e in eps if e["peak"] >= pd.Timestamp("2009-12-01")]


EPS = episodes()
rowsA, casesA, heat = [], [], []
for k, e in enumerate(EPS):
    p, o, t = e["peak"], e["obs"], e["trough"]
    io = max(ix(o), ix(p) + 20)
    o2 = DATES[min(io, ix(t))] if t > p else o
    if t <= o2: o2 = o
    ongoing = e["rec"] is None
    eid = f"E{p:%Y%m}"
    rk6 = rank_next(t, 126) if not ongoing else {}
    rk12 = rank_next(t, 252) if not ongoing else {}
    hrow = dict(id=eid, peak=f"{p:%Y-%m-%d}", obs=f"{o2:%Y-%m-%d}", trough=f"{t:%Y-%m-%d}",
                rec=None if ongoing else f"{e['rec']:%Y-%m-%d}", mdd=e["mdd"], ndx_obs=float(NDX[o2] / NDX[p] - 1),
                spx_mdd=float(SPX[p:(e["rec"] or LAST)].min() / SPX[p] - 1), ongoing=ongoing, th={})
    for th in TH:
        s1 = theme_stats(th, p, o2)
        if s1 is None: continue
        s2 = theme_stats(th, o2, t) if t > o2 else None
        s3 = theme_stats(th, p, t)
        f = {h: fwd(th, t, h) for h in (63, 126, 252)} if not ongoing else {}
        hrow["th"][th] = dict(ex1=s1["ex"], br1=s1["br"], ex2=None if s2 is None else s2["ex"],
                              ex3=s3["ex"] if s3 else None, f63=f.get(63), f126=f.get(126), f252=f.get(252),
                              rk6=rk6.get(th), rk12=rk12.get(th))
        strong = s1["br"] >= 0.70 and s1["ex"] >= 0.05
        if strong:
            ld = pick_leader(th, p, o2)
            lf = leader_feat(ld, p, o2) if ld else None
            held = None if s2 is None else bool(s2["ex"] > 0)
            casesA.append(dict(kind="조정", id=f"{eid}-{th}", ep=eid, year=p.year, th=th, type=ttype(th), etf=M["themes"][th]["etf"],
                               a=f"{p:%Y-%m-%d}", b=f"{o2:%Y-%m-%d}", t=f"{t:%Y-%m-%d}", ongoing=ongoing,
                               ndx=s1["ndx"], ndx_mdd=e["mdd"], n=s1["n"], med=s1["med"], ex=s1["ex"], br=s1["br"], up=s1["up"],
                               ex2=None if s2 is None else s2["ex"], br2=None if s2 is None else s2["br"],
                               ndx2=None if s2 is None else s2["ndx"], held=held,
                               f63=f.get(63), f126=f.get(126), f252=f.get(252), rk6=rk6.get(th), rk12=rk12.get(th),
                               ld=lf, ldf=leader_feat(ld, p, t) if ld else None, ser=series(th, p, ld)))
    if ongoing:  # 진행 중인 조정: 고점→오늘 기준 '현재' 사례
        for th in TH:
            s1 = theme_stats(th, p, LAST)
            if s1 is None: continue
            hrow["th"][th]["exnow"] = s1["ex"]; hrow["th"][th]["brnow"] = s1["br"]; hrow["th"][th]["mednow"] = s1["med"]
            if s1["br"] >= 0.70 and s1["ex"] >= 0.05:
                ld = pick_leader(th, p, LAST); lf = leader_feat(ld, p, LAST) if ld else None
                casesA.append(dict(kind="현재", id=f"NOW-{th}", ep=eid, year=LAST.year, th=th, type=ttype(th), etf=M["themes"][th]["etf"],
                                   a=f"{p:%Y-%m-%d}", b=f"{LAST:%Y-%m-%d}", t=f"{t:%Y-%m-%d}", ongoing=True, ndx=s1["ndx"], ndx_mdd=e["mdd"],
                                   n=s1["n"], med=s1["med"], ex=s1["ex"], br=s1["br"], up=s1["up"], ld=lf, ldf=lf, ser=series(th, p, ld)))
    heat.append(hrow)

# ---------- 구간 B: 약세 분기 ----------
q = NDX.resample("QE").last(); qs = NDX.groupby(NDX.index.to_period("Q")).apply(lambda s: s.index[0])
casesB, qrows = [], []
for per, first in qs.items():
    if per.year < 2010: continue
    days = NDX[NDX.index.to_period("Q") == per]
    a0 = DATES[ix(first) - 1]  # 직전 분기 말
    b = days.index[-1]
    rn = NDX[b] / NDX[a0] - 1
    ongoing = b == LAST
    qrow = dict(q=str(per), a=f"{a0:%Y-%m-%d}", b=f"{b:%Y-%m-%d}", ndx=float(rn), spx=float(SPX[b] / SPX[a0] - 1), weak=bool(rn <= 0.02), top=[])
    if rn <= 0.02:
        lst = []
        for th in TH:
            s1 = theme_stats(th, a0, b)
            if s1 is None: continue
            lst.append((th, s1))
            if s1["br"] >= 0.70 and s1["ex"] >= 0.05:
                ld = pick_leader(th, a0, b); lf = leader_feat(ld, a0, b) if ld else None
                f = {h: fwd(th, b, h) for h in (21, 63, 126, 252)}
                rk = rank_next(b, 252)
                casesB.append(dict(kind="약세분기", id=f"Q{per}-{th}", q=str(per), year=per.year, th=th, type=ttype(th),
                                   etf=M["themes"][th]["etf"], a=f"{a0:%Y-%m-%d}", b=f"{b:%Y-%m-%d}", ongoing=ongoing,
                                   ndx=s1["ndx"], n=s1["n"], med=s1["med"], ex=s1["ex"], br=s1["br"], up=s1["up"],
                                   f21=f[21], f63=f[63], f126=f[126], f252=f[252], rk12=rk.get(th), ld=lf, ser=series(th, a0, ld)))
        lst.sort(key=lambda x: -x[1]["ex"])
        qrow["top"] = [dict(th=t, ex=s["ex"], br=s["br"]) for t, s in lst[:5]]
    qrows.append(qrow)

ALL = casesA + casesB
json.dump(dict(eps=heat, quarters=qrows, cases=ALL, themes={k: dict(etf=v["etf"], tk=TH[k], type=ttype(k)) for k, v in M["themes"].items()},
               asof=f"{LAST:%Y-%m-%d}", tickers={t: v for t, v in M["tickers"].items()}),
          open(D / "thm.json", "w"), ensure_ascii=False, default=lambda o: None if o != o else o)
flat = []
for c in ALL:
    r = {k: v for k, v in c.items() if k not in ("ld", "ldf", "ser")}
    for k, v in (c["ld"] or {}).items(): r["ld_" + k] = v
    flat.append(r)
pd.DataFrame(flat).to_csv(D / "cases.csv", index=False)
print("eps", len(EPS), "A", len(casesA), "B", len(casesB))
for e in heat: print(e["id"], e["peak"], e["obs"], e["trough"], e["rec"], round(e["mdd"], 3))
