"""−85% vs −87% vs −89% 매수 비교 (수직 낙하, 고점→−85% 60거래일 넘게 조건). 익절·정리 규칙 동일."""
import numpy as np, pandas as pd
from ipo_v85b import touches
from ipo_v85b_grid import trade, pf
base = {e["tk"]: (j, P) for e, j, P in touches(0.85) if e["vert"] and j - e["i_pk"] > 60}
for th in (0.85, 0.87, 0.89, 0.90):
    T = {e["tk"]: (e, j, P) for e, j, P in touches(th) if e["vert"] and e["tk"] in base}
    for tp, H in ((0.07, 20), (0.10, 10), (0.10, 20)):
        R = [(trade(e["S"], j, P, "limit", tp, H, None), e["S"]["d"][j][:4]) for e, j, P in T.values()]
        R = [(r, y) for r, y in R if r]; x = np.array([r[0] for r, y in R]); y = np.array([y for r, y in R])
        print(f"−{th*100:.0f}% +{tp*100:.0f}%/{H}일: 닿음 {len(T)}/{len(base)} 끝난 {len(x)}건 승률 {(x>0).mean()*100:.0f}% PF {pf(x):.2f} 평균 {x.mean()*100:+.1f}% 최악 {x.min()*100:.0f}% | ~2025 {pf(x[y<'2026']):.2f} 2026 {pf(x[y=='2026']):.2f}")
# −89% 못 온 종목: −85%에서 샀다면 결과
T89 = {e["tk"] for e, j, P in touches(0.89)}
miss = [(e, j, P) for e, j, P in touches(0.85) if e["vert"] and j - e["i_pk"] > 60 and e["tk"] not in T89]
x = np.array([r[0] for r in (trade(e["S"], j, P, "limit", 0.07, 20, None) for e, j, P in miss) if r])
print("−89% 안 온 종목", len(miss), f"→ −85%에서 샀다면 +7%/20일 승률 {(x>0).mean()*100:.0f}% 평균 {x.mean()*100:+.1f}%")
# 반반: −85% 절반 + −89% 절반
rs = []
for e, j, P in touches(0.85):
    if not (e["vert"] and j - e["i_pk"] > 60): continue
    S = e["S"]; o, h, l, c = S["o"], S["h"], S["l"], S["c"]; n = len(c); pk = e["peak"]
    p1 = min(P, o[j]); fills = [(j, p1)]; P2 = pk * 0.11
    for tp, H in ((0.07, 20),):
        k = j; sold = None
        i = j
        if l[j] <= P2: fills.append((j, min(P2, o[j])))
        end = j + H
        if end >= n and S["d"][-1] > "2026-12-10": break
        for i in range(j + 1, min(n, end + 1)):
            if len(fills) == 1 and l[i] <= P2: fills.append((i, min(P2, o[i]))); continue
            avg = np.mean([f[1] for f in fills])
            if h[i] >= avg * (1 + tp): sold = max(avg * (1 + tp), o[i]); break
        avg = np.mean([f[1] for f in fills]); q = len(fills)
        out = sold if sold else c[min(i, n - 1)]
        rs.append(((out / avg - 1 - 0.0023) * q / 2, q))
x = np.array([r[0] for r in rs]); print(f"반반(−85% 절반·−89% 절반, 평단 +7%/20일, 계획 금액 대비): {len(x)}건 승률 {(x>0).mean()*100:.0f}% PF {pf(x):.2f} 평균 {x.mean()*100:+.1f}% 최악 {x.min()*100:.0f}% · 2차 체결 {np.mean([r[1]==2 for r in rs])*100:.0f}%")
