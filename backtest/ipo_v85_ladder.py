"""−85% 가격 ~ 그 −10%(고점 −85%~−86.5%) 분할매수 vs −85% 한 번에. 같은 51종목(수직 낙하, 고점→−85% 60거래일 넘게).
평단 +tp 지정가 전량(새로 산 날은 안 팖), 첫 매수 뒤 H거래일째 종가 정리. 계획 금액 = 칸 수 전부 기준, 투입 대비도 같이."""
import numpy as np
from ipo_v85b import touches, COST
from ipo_v85b_grid import pf
def ladder(S, j, P, k, tp, H):
    o, h, l, c, d = S["o"], S["h"], S["l"], S["c"], S["d"]; n = len(c)
    lv = [P * (1 - 0.10 * i / (k - 1)) for i in range(k)] if k > 1 else [P]
    if j + H >= n and d[-1] > "2026-12-10": return None
    got = []; end = min(n - 1, j + H)
    for i in range(j, end + 1):
        new = False
        for q in lv[len(got):]:
            if l[i] <= q: got.append(min(q, o[i])); new = True
            else: break
        if i > j and not new:
            avg = len(got) / sum(1 / g for g in got)   # 같은 금액씩 → 조화평균
            if h[i] >= avg * (1 + tp):
                out = max(avg * (1 + tp), o[i]); break
    else:
        out = c[end]
    inv = len(got); val = sum(out / g for g in got) * (1 - COST)
    return (val - inv) / k, (val - inv) / inv, inv
T = [(e, j, P) for e, j, P in touches(0.85) if e["vert"] and j - e["i_pk"] > 60]
for tp, H in ((0.07, 20), (0.10, 10), (0.10, 20)):
    for k in (1, 3, 5, 10):
        R = [ladder(e["S"], j, P, k, tp, H) for e, j, P in T]; R = [r for r in R if r]
        pl = np.array([r[0] for r in R]); iv = np.array([r[1] for r in R]); nf = np.array([r[2] for r in R])
        print(f"+{tp*100:.0f}%/{H}일 {k}분할: {len(R)}건 승률 {(iv>0).mean()*100:.0f}% | 계획 금액 대비 평균 {pl.mean()*100:+.2f}% PF {pf(pl):.2f} 최악 {pl.min()*100:.1f}% | 투입 대비 평균 {iv.mean()*100:+.1f}% 최악 {iv.min()*100:.0f}% | 평균 체결 {nf.mean():.1f}칸, 다 찬 비율 {(nf==k).mean()*100:.0f}%")
