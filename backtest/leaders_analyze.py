"""이벤트 스터디 결과 요약 (국장/미장 공통). python leaders_analyze.py [us]"""
import sys
import numpy as np
import pandas as pd
from leaders_events import OUT, prep

US = "us" in sys.argv
COST = 0.001 if US else 0.0023
px = pd.read_csv(OUT / ("us_leaders_px.csv.gz" if US else "leaders_px.csv.gz"), parse_dates=["Date"])
e = pd.read_csv(OUT / ("us_ath_break_events.csv" if US else "ath_break_events.csv"))
G = {t: prep(d, US) for t, d in px[~px.ticker.str.startswith("^")].groupby("ticker")}
pd.set_option("display.width", 250)

# 런업 (신고가일 고가 / 직전 250일 최저가) — 당시 알 수 있는 정보
run = {}
for (t, a), _ in e.groupby(["ticker", "ath_date"]):
    d = G[t]; i = int(d.index[d.Date == pd.Timestamp(a)][0])
    run[(t, a)] = d.High[i] / d.Low[max(0, i - 250):i + 1].min()
e["runup"] = [run[(t, a)] for t, a in zip(e.ticker, e.ath_date)]
e["tr"] = np.where(e.up20 >= 0.10, 0.10, e.c20) - COST

# 기준: 신고가 후 60일 내 아무 날 종가 매수
b = []
for t, d in G.items():
    h, c = d.High.to_numpy(), d.Close.to_numpy(); rm = np.maximum.accumulate(h); last = None
    for k in range(250, len(d) - 21):
        if h[k] > rm[k - 1]:
            last = k; continue
        if last is not None and k - last <= 60 and not d.bad.iloc[k - 5:k + 21].any():
            b.append(h[k + 1:k + 21].max() / c[k] - 1)
b = pd.Series(b)
print(f"기준(신고가 후 60일 내 아무날 종가매수): n={len(b)} 20일내+10%={(b >= .1).mean():.1%} 최대반등20중위={b.median():.1%}")


def summ(g):
    r = {"n": len(g), "종목수": g.ticker.nunique(), "신고가후일수": g.days_from_ath.median(), "고점대비": g.dd_from_ath.median()}
    for hz in [5, 10, 20, 60, 120]:
        r[f"최대반등{hz}"] = g[f"up{hz}"].median()
    r["20일내+10%"] = (g.up20 >= .1).mean(); r["20일MDD중위"] = g.dd20.median()
    r["120일내신고가재돌파"] = g.ath_again_days.notna().mean()
    r["승률(20일,+10%익절)"] = (g.tr > 0).mean(); r["PF"] = g.tr[g.tr > 0].sum() / -g.tr[g.tr < 0].sum()
    return pd.Series(r)


print(e.groupby("sig").apply(summ, include_groups=False).round(3).T.to_string())


def st_(g):
    return pd.Series({"n": len(g), "승률": (g.tr > 0).mean(), "+10%": (g.up20 >= .1).mean(), "평균": g.tr.mean(),
                      "PF": g.tr[g.tr > 0].sum() / max(1e-9, -g.tr[g.tr < 0].sum())})


splits = {
    "런업": lambda g: pd.cut(g.runup, [0, 2, 3, 5, 999], labels=["<2배", "2-3배", "3-5배", "5배+"]),
    "고점대비": lambda g: pd.cut(g.dd_from_ath, [-1, -.4, -.3, -.2, -.1, 0], labels=["<-40%", "-40~-30", "-30~-20", "-20~-10", "-10~0"]),
    "신고가후일수": lambda g: pd.cut(g.days_from_ath, [0, 5, 10, 20, 40, 9999], labels=["1-5", "6-10", "11-20", "21-40", "41+"]),
    "지수EMA60위": lambda g: g.mkt_up,
    "이탈일거래량": lambda g: pd.cut(g.vol_ratio, [0, .7, 1, 1.5, 2.5, 999], labels=["<0.7", "0.7-1", "1-1.5", "1.5-2.5", "2.5+"]),
}
for sig in ["KJ_T", "E20_C", "E60_C"]:
    g = e[e.sig == sig]
    print("=====", sig)
    for k, f in splits.items():
        print("--", k); print(g.groupby(f(g), observed=True).apply(st_, include_groups=False).round(3).to_string())


def ladder(r, steps=(0,), tp=0.10, hold=30, w=None):
    d = G[r.ticker]; o, h, l, c = (d[k].to_numpy() for k in ["Open", "High", "Low", "Close"]); k0 = int(r.k); n = len(d)
    if k0 + hold >= n:
        return np.nan
    lv = [r.entry * (1 + s) for s in steps]; w = w or [1] * len(steps); buys = [(r.entry, w[0])]
    for k in range(k0, k0 + hold + 1):
        if k > k0:
            avg = sum(p * q for p, q in buys) / sum(q for _, q in buys)
            if h[k] >= avg * (1 + tp):
                return (tp - COST) * sum(q for _, q in buys) / sum(w)
        for i in range(len(buys), len(lv)):
            if l[k] <= lv[i]:
                buys.append((min(o[k], lv[i]) if k > k0 else lv[i], w[i]))
    avg = sum(p * q for p, q in buys) / sum(q for _, q in buys)
    return (c[k0 + hold] / avg - 1 - COST) * sum(q for _, q in buys) / sum(w)


def stt(x):
    x = pd.Series(x).dropna()
    return f"n={len(x)} 승률={(x > 0).mean():.1%} 평균={x.mean():+.2%} PF={x[x > 0].sum() / -x[x < 0].sum():.2f} 하위10%={x.quantile(.1):+.1%}"


kt = e[e.sig == "KJ_T"]
F = {"전체": kt.index == kt.index, "런업3배+": kt.runup >= 3, "런업3배+ & 고점대비≤-30%": (kt.runup >= 3) & (kt.dd_from_ath <= -0.3),
     "런업2배+ & 고점대비≤-20%": (kt.runup >= 2) & (kt.dd_from_ath <= -0.2)}
P = {"1회": dict(steps=(0,)), "2분할 0/-10% 1:1": dict(steps=(0, -0.10)), "3분할 0/-10/-20 1:1:1": dict(steps=(0, -0.10, -0.20)),
     "3분할 1:1:2": dict(steps=(0, -0.10, -0.20), w=[1, 1, 2])}
print("===== 기준선 장중터치 분할매수 (평단+10% 익절, 30일 시간청산, 계획금액 대비)")
for fn, m in F.items():
    print("--", fn)
    for pn, p in P.items():
        print(f"   {pn:22s}", stt([ladder(r, **p) for r in kt[m].itertuples()]))
kt = kt.assign(era=pd.cut(pd.to_datetime(kt.date).dt.year, [1990, 2012, 2016, 2020, 2023, 2027], labels=["~2012", "13-16", "17-20", "21-23", "24-26"]))
print("--- 연대별 (기준선 터치 1회, 런업3배+)")
for era, g in kt[kt.runup >= 3].groupby("era", observed=True):
    print(era, stt([ladder(r) for r in g.itertuples()]))
e.to_csv(OUT / ("us_ath_break_events.csv" if US else "ath_break_events.csv"), index=False, encoding="utf-8-sig")
