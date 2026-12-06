"""고점 대비 -50~-60% 분할 구간에 기준선120 / EMA240 이 겹치는지 vs 성과.
선 위치 = 1차 체결일 전날 선 값의 고점 대비 위치. 매수 구간(-50~-60%, 테마 -55~-60%)에서 ±3%p 여유를 둔 범위 안이면 '중첩'.
결과: ① 기존 기준(평단 +20% 60일 안 익절, 아니면 60일째 종가) ② 익절 +20% / 손절 3차가 -10%(기간청산 없음)"""
import numpy as np, pandas as pd
from pl_signals import OUT, load, indicators
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
S = pd.read_csv(OUT / "pl_prebounce.csv.gz")
S = S[S.cond.isin(["DD50", "DD55"])].copy()
L, px, sh = load(); G = {t: g for t, g in px.groupby("ticker")}; D = {}
def get(tk, us):
    if tk not in D: D[tk] = indicators(G[tk], us)
    return D[tk]
MAXH = 250
def sim(d, k0, peak, steps, tp, sl, cost):
    o, h, l, c = (d[x].to_numpy(float) for x in ["Open", "High", "Low", "Close"]); n = len(c)
    lv = [peak * (1 + s) for s in steps]; stop = lv[-1] * (1 + sl); f = []
    for i in range(k0, min(n, k0 + MAXH + 1)):
        for j in range(len(f), 3):
            if l[i] <= lv[j]: f.append(lv[j] if i == k0 else min(o[i], lv[j]))
        a = np.mean(f)
        if l[i] <= stop: return (min(o[i], stop) if i > k0 else stop) / a - 1 - cost
        if i > k0 and h[i] >= a * (1 + tp): return tp - cost
    return np.nan
rows = []
for r in S.itertuples():
    d = get(r.tk, r.m == "US"); k = int(r.k); pk = r.peak_px
    steps = (-0.50, -0.55, -0.60) if r.cond == "DD50" else (-0.55, -0.575, -0.60)
    top, bot = 1 + steps[0] + 0.03, 1 + steps[-1] - 0.03
    rec = dict(idx=r.Index)
    for nm, col in [("kj", "kj"), ("e240", "ema240")]:
        v = d[col].iloc[k - 1] / pk
        rec[f"{nm}_pos"] = v - 1
        rec[f"{nm}_zone"] = "구간 위(이미 이탈)" if v > top else ("중첩" if v >= bot else "구간 아래")
    cost = 0.0023 if r.m == "KR" else 0.001
    rec["ret_sl"] = sim(d, k, pk, steps, 0.20, -0.10, cost)
    rows.append(rec)
S = S.join(pd.DataFrame(rows).set_index("idx"))
S["both"] = np.select([(S.kj_zone == "중첩") & (S.e240_zone == "중첩"), (S.kj_zone == "중첩") | (S.e240_zone == "중첩")],
                      ["둘 다 중첩", "하나만 중첩"], "중첩 없음")
def st(g):
    g1 = g[g.c60.notna()]
    r = np.where(g1.up60 >= 0.20, 0.20, g1.c60) - g1.cost; r = pd.Series(r)
    s = g.ret_sl.dropna()
    pf = lambda x: x[x > 0].sum() / max(1e-9, -x[x < 0].sum())
    return pd.Series({"n": len(g), "구간수": g.ep.nunique(), "승률60일": (r > 0).mean(), "평균60일": r.mean(), "PF60일": pf(r),
                      "+20%도달": (g1.up60 >= 0.20).mean(), "MAE60중위": g1.mae60.median(),
                      "승률(손절)": (s > 0).mean(), "평균(손절)": s.mean(), "PF(손절)": pf(s)})
for col in ["kj_zone", "e240_zone", "both"]:
    print(f"\n===== {col}")
    print(S.groupby(["cond", "m", col]).apply(st, include_groups=False).round(3).to_string())
print("\n===== 국장+미장 합산")
for col in ["kj_zone", "e240_zone", "both"]:
    print(S.groupby(["cond", col]).apply(st, include_groups=False).round(3).to_string())
S.to_csv(OUT / "pl_confluence.csv.gz", index=False)
