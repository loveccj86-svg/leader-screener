"""수직 낙하 −85% 단타 다듬은 규칙 확인: 고점→−85% 60거래일 넘게 걸린 것만, 매수·익절·보유일 비교, 2026 따로."""
import numpy as np, pandas as pd
from ipo_v85b import touches
from ipo_v85b_grid import trade, pf
T = [t for t in touches(0.85) if t[0]["vert"]]
for lbl, sel in (("전체", lambda e, j: True), ("고점→−85% 60일 넘게", lambda e, j: j - e["i_pk"] > 60), ("60일 안(빠른 추락)", lambda e, j: j - e["i_pk"] <= 60)):
    print("==", lbl)
    for entry in ("limit", "next"):
        for tp, H in ((0.05, 10), (0.07, 20), (0.10, 10), (0.10, 20), (0.10, 40), (0.15, 20)):
            R = [(trade(e["S"], j, P, entry, tp, H, None), e["S"]["d"][j][:4]) for e, j, P in T if sel(e, j)]
            R = [(r, y) for r, y in R if r]; x = np.array([r[0] for r, y in R]); y = np.array([y for r, y in R])
            a, b = x[y < "2026"], x[y == "2026"]
            print(f"  {'닿은 가격' if entry=='limit' else '다음날 시가'} +{tp*100:.0f}%/{H}일: {len(x)}건 승률 {(x>0).mean()*100:.0f}% PF {pf(x):.2f} 평균 {x.mean()*100:+.1f}% 최악 {x.min()*100:.0f}% | ~2025 {len(a)}건 PF {pf(a):.2f} / 2026 {len(b)}건 PF {pf(b):.2f}")
