"""수직 낙하 −85% 단타: 매수 방식 × 익절 × 보유일 × 손절 (상장폐지 포함 marcap 표본)."""
import numpy as np, pandas as pd
from ipo_v85b import touches, COST
def pf(x):
    x = np.asarray(x); w = x[x > 0].sum(); l = -x[x <= 0].sum(); return w / l if l > 0 else np.inf
def trade(S, j, P, entry, tp, H, stop):
    o, h, l, c = S["o"], S["h"], S["l"], S["c"]; n = len(c)
    if entry == "limit": p, k = min(P, o[j]), j
    elif entry == "close": p, k = c[j], j
    elif entry == "next": 
        if j + 1 >= n: return None
        p, k = o[j + 1], j + 1
    if k + H >= n and S["d"][-1] > "2026-12-01": return None   # 아직 기간 안 끝남
    for i in range(k + 1, min(n, k + H + 1)):
        if h[i] >= p * (1 + tp): return max(p * (1 + tp), o[i]) / p - 1 - COST, "tp", i - k
        if stop and c[i] <= p * (1 - stop): return c[i] / p - 1 - COST, "sl", i - k
    i = min(n - 1, k + H); return c[i] / p - 1 - COST, ("dl" if i == n - 1 and n - 1 < k + H else "time"), i - k
T = [t for t in touches(0.85) if t[0]["vert"]]
rows = []
for entry in ("limit", "close", "next"):
    for tp in (0.05, 0.07, 0.10, 0.15, 0.20):
        for H in (5, 10, 20, 40):
            for stop in (None, 0.10, 0.15, 0.20):
                R = [trade(e["S"], j, P, entry, tp, H, stop) for e, j, P in T]
                R = [r for r in R if r]; x = np.array([r[0] for r in R])
                rows.append(dict(entry=entry, tp=tp, H=H, stop=stop or 0, n=len(x), win=(x > 0).mean(), pf=pf(x), avg=x.mean(), worst=x.min(), tp_rate=np.mean([r[1] == "tp" for r in R])))
G = pd.DataFrame(rows); G.to_csv("results_lh/ipo_v85b_grid.csv", index=False)
pd.set_option("display.width", 200)
print(G[(G.stop == 0) & (G.H == 20)].round(3).to_string())
print(G[(G.entry == "limit") & (G.tp == 0.10)].round(3).to_string())
print(G.sort_values("pf", ascending=False).head(15).round(3).to_string())
