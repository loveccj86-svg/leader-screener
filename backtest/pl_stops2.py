"""기간 청산 없이 '익절% 또는 손절%'로만 끝내는 손절 sweep (최대 250봉, 그때까지 미결이면 종가 청산·별도 집계)
대상: 기준선120·엔벨10 첫 이탈(신고가 60일 안, 기준선은 국장 선반등 필터 적용), 고점-50%(실적), 고점-55%(테마) 3분할
같은 봉에 손절·익절이 다 닿으면 손절 우선. 손절가 아래로 갭하락하면 시가 체결."""
import numpy as np, pandas as pd
from pl_signals import OUT, load, indicators
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
S = pd.read_csv(OUT / "pl_prebounce.csv.gz")
E10 = pd.read_csv(OUT / "pl_signals.csv.gz"); E10["cond"] = E10.cond.astype(str)
E10 = E10[(E10.cond == "ENV10") & (E10.n == 1)]
L, px, sh = load(); G = {t: g for t, g in px.groupby("ticker")}; D = {}
def arr(tk, us):
    if tk not in D:
        d = indicators(G[tk], us); D[tk] = {k: d[k].to_numpy(float) for k in ["Open", "High", "Low", "Close"]}
    return D[tk]
MAXH = 250
def sim_line(a, k, entry, tp, sl, cost, be=None):
    o, h, l, c = a["Open"], a["High"], a["Low"], a["Close"]; n = len(c)
    stop = entry * (1 + sl); mx = entry
    for i in range(k, min(n, k + MAXH + 1)):
        if l[i] <= stop:
            p = stop if i == k else min(o[i], stop)
            return p / entry - 1 - cost, i - k, "손절" if stop < entry else "본전"
        if i > k and h[i] >= entry * (1 + tp):
            return tp - cost, i - k, "익절"
        mx = max(mx, h[i])
        if be is not None and mx >= entry * (1 + be): stop = max(stop, entry * 1.0)
    j = min(n - 1, k + MAXH)
    return (c[j] / entry - 1 - cost, j - k, "미결") if j == k + MAXH else (np.nan, 0, "데이터끝")
def sim_ladder(a, k0, peak, steps, tp, sl, cost):
    """sl = 마지막(3차) 매수가 아래 %. 손익은 평단 기준"""
    o, h, l, c = a["Open"], a["High"], a["Low"], a["Close"]; n = len(c)
    lv = [peak * (1 + s) for s in steps]; stop = lv[-1] * (1 + sl); fills = []
    for i in range(k0, min(n, k0 + MAXH + 1)):
        for j in range(len(fills), 3):
            if l[i] <= lv[j]:
                fills.append(lv[j] if i == k0 else min(o[i], lv[j]))
        avg = np.mean(fills)
        if l[i] <= stop:
            p = min(o[i], stop) if i > k0 else stop
            return p / avg - 1 - cost, i - k0, "손절", len(fills)
        if i > k0 and h[i] >= avg * (1 + tp):
            return tp - cost, i - k0, "익절", len(fills)
    j = min(n - 1, k0 + MAXH)
    return (c[j] / np.mean(fills) - 1 - cost, j - k0, "미결", len(fills)) if j == k0 + MAXH else (np.nan, 0, "데이터끝", len(fills))
rows = []
K = S[(S.cond == "KJ120") & (S.days_from_high <= 60)].copy()
K["ok"] = np.where(K.m == "KR", (K.pre_bounce < 0.30) & (K.legs20 < 2), True)
K = K[K.ok]
E = E10[E10.days_from_high <= 60]
for grp, F in [("기준선120", K), ("엔벨10", E)]:
    for r in F.itertuples():
        a = arr(r.tk, r.m == "US"); cost = 0.0023 if r.m == "KR" else 0.001
        for tp in [0.10, 0.15]:
            for sl in [-0.05, -0.07, -0.10, -0.12, -0.15, -0.20, -0.25]:
                for be in [None, 0.07]:
                    ret, hd, ex = sim_line(a, int(r.k), r.entry, tp, sl, cost, be)
                    rows.append(dict(m=r.m, grp=grp, cls=r.cls, tp=tp, sl=sl, be="본전이동" if be else "-", ret=ret, hold=hd, exit=ex, ep=r.ep))
for grp in ["DD50", "DD55"]:
    F = S[S.cond == grp]; steps = (-0.50, -0.55, -0.60) if grp == "DD50" else (-0.55, -0.575, -0.60)
    for r in F.itertuples():
        a = arr(r.tk, r.m == "US"); cost = 0.0023 if r.m == "KR" else 0.001
        for tp in [0.15, 0.20]:
            for sl in [-0.05, -0.10, -0.15, -0.20, -0.25]:
                ret, hd, ex, nf = sim_ladder(a, int(r.k), r.peak_px, steps, tp, sl, cost)
                rows.append(dict(m=r.m, grp=grp, cls=r.cls, tp=tp, sl=sl, be="-", ret=ret, hold=hd, exit=ex, ep=r.ep))
R = pd.DataFrame(rows).dropna(subset=["ret"])
def st(g):
    w, ls = g.ret[g.ret > 0], g.ret[g.ret <= 0]; W = (g.ret > 0).mean()
    Rr = w.mean() / -ls.mean() if len(ls) and ls.mean() < 0 else np.nan
    return pd.Series({"n": len(g), "승률": W, "평균": g.ret.mean(), "PF": w.sum() / -ls.sum() if ls.sum() < 0 else np.nan,
                      "손절비율": (g.exit == "손절").mean(), "미결": (g.exit == "미결").mean(), "최대손실": g.ret.min(),
                      "손실5%": g.ret.quantile(0.05), "보유중위": g.hold.median(), "켈리": W - (1 - W) / Rr if Rr == Rr else np.nan})
out = R.groupby(["grp", "m", "tp", "be", "sl"]).apply(st, include_groups=False).round(3)
print(out.to_string())
out.to_csv(OUT / "pl_stops2.csv")
# 손절 체결가 슬리피지: 손절 체결이 손절가보다 얼마나 나빴나 (갭하락)
X = R[(R.exit == "손절") & (R.be == "-")].copy(); X["slip"] = X.ret + 0 - X.sl
print("\n손절 체결 실제손실 - 손절% (갭하락 추가손실) 분포")
print(X.groupby(["grp", "m"]).slip.describe(percentiles=[.5, .9, .99]).round(3).to_string())
