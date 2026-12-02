"""손절 sweep + 비중(켈리) — 첫 이탈(조건 1~5)과 조건 6·7"""
import numpy as np, pandas as pd
from pl_signals import OUT, load, indicators
pd.set_option("display.width", 250)
S = pd.read_csv(OUT / "pl_signals.csv.gz")
L, px, sh = load()
G = {t: g for t, g in px.groupby("ticker")}
D = {}
def arr(tk, us):
    if tk not in D:
        d = indicators(G[tk], us); D[tk] = {k: d[k].to_numpy(float) for k in ["Open", "High", "Low", "Close"]}
    return D[tk]
STOPS = [None, -0.03, -0.05, -0.07, -0.10, -0.12, -0.15, -0.20, -0.25, -0.30]
def sim(a, k, entry, tp, hold, stop, cost, start):
    o, h, l, c = a["Open"], a["High"], a["Low"], a["Close"]; n = len(c)
    if k + hold >= n: return np.nan
    for i in range(start, k + hold + 1):
        if stop is not None and l[i] <= entry * (1 + stop):
            px_ = min(o[i], entry * (1 + stop)) if i > k else entry * (1 + stop)
            return px_ / entry - 1 - cost
        if i > k and h[i] >= entry * (1 + tp):
            return tp - cost
    return c[k + hold] / entry - 1 - cost
rows = []
F = S[((S.cond.isin(["ENV10", "ENV20", "KJ120", "EMA240", "EMA20"])) & (S.n == 1)) | S.cond.isin(["DD50", "DD55"])]
for r in F.itertuples():
    a = arr(r.tk, r.m == "US"); cost = 0.0023 if r.m == "KR" else 0.001
    dd = r.cond in ("DD50", "DD55")
    tp, hold = (0.20, 60) if dd else (0.10, 20)
    for st in STOPS:
        rows.append(dict(m=r.m, cond=r.cond, cls=r.cls, after_peak=r.after_peak, stop=("없음" if st is None else f"{int(st*100)}%"),
                         ret=sim(a, int(r.k), r.entry, tp, hold, st, cost, int(r.k))))
R = pd.DataFrame(rows).dropna()
def st(g):
    w, ls = g.ret[g.ret > 0], g.ret[g.ret <= 0]
    W = (g.ret > 0).mean(); Rr = w.mean() / -ls.mean() if len(ls) and ls.mean() < 0 else np.nan
    return pd.Series({"n": len(g), "승률": W, "평균": g.ret.mean(), "평균이익": w.mean(), "평균손실": ls.mean(),
                      "PF": w.sum() / -ls.sum() if ls.sum() < 0 else np.nan, "켈리": W - (1 - W) / Rr if Rr == Rr else np.nan})
order = ["없음", "-3%", "-5%", "-7%", "-10%", "-12%", "-15%", "-20%", "-25%", "-30%"]
R["stop"] = pd.Categorical(R.stop, order)
R["grp"] = np.where(R.cond.isin(["DD50", "DD55"]), R.cond, np.where(R.cls == "테마", "1~5 테마주", "1~5 실적주"))
out = R.groupby(["m", "grp", "stop"], observed=True).apply(st, include_groups=False).round(3)
print(out.to_string())
out.to_csv(OUT / "pl_stops.csv")
print("\n-- 상승 구간 안 첫 이탈만 (1~5)")
R2 = R[~R.cond.isin(["DD50", "DD55"]) & ~R.after_peak]
print(R2.groupby(["m", "grp", "stop"], observed=True).apply(st, include_groups=False).round(3).to_string())
