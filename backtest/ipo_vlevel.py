"""Jin 12/22 20:42: 수직 낙하 신규상장주는 고점 대비 몇 % 이상에서 반등이 잘 나오나.
각 하락률 첫 터치(고점 갱신 전)에 그 가격 지정가 매수(시가가 낮으면 시가) → 20거래일 안 +10% 지정가, 못 닿으면 20일째 종가 정리. 산 날은 안 팖."""
import numpy as np, pandas as pd
import ipo_broad as BR
COST = 0.0023
F = pd.read_csv("results_lh/ipo_feat50.csv").set_index("key")
def pf(x):
    x = np.asarray(x); w = x[x > 0].sum(); l = -x[x <= 0].sum(); return w / l if l > 0 else np.inf
rows = []
for e in BR.EV:
    f = F.loc[e["key"]]; vert = bool(f.days_pk_hit < 5 or f.big >= 0.3)
    X = e["S"]; o, h, l, c, d = X["o"], X["h"], X["l"], X["c"], X["d"]; n = len(c); pk = e["peak"]
    for dd in range(50, 95, 5):
        P = pk * (1 - dd / 100); j = None
        for i in range(e["i_pk"] + 1, n):
            if h[i] > pk: break
            if l[i] <= P: j = i; break
        if j is None or j + 20 >= n: continue
        p = min(P, o[j]); got = None
        for i in range(j + 1, j + 21):
            if h[i] >= p * 1.10: got = i; break
        r = (max(p * 1.10, o[got]) / p - 1 - COST) if got else (c[j + 20] / p - 1 - COST)
        rows.append(dict(key=e["key"], vert=vert, dd=dd, hit=got is not None, ret=r, mx60=h[j + 1:min(n, j + 61)].max() / p - 1, mn20=l[j + 1:j + 21].min() / p - 1, yr=int(d[j][:4])))
D = pd.DataFrame(rows); D.to_csv("results_lh/ipo_vlevel.csv", index=False)
for vert in (True, False):
    print("== 수직 낙하" if vert else "== 수직 아님")
    for dd, x in D[D.vert == vert].groupby("dd"):
        a, b = x[x.yr <= 2021], x[x.yr >= 2022]
        print(f"  −{dd}%: {len(x)}건 20일 안 +10% {x.hit.mean()*100:.0f}% | +10%/20일 승률 {(x.ret>0).mean()*100:.0f}% PF {pf(x.ret):.2f} 평균 {x.ret.mean()*100:+.1f}% | 20일 안 최저 중앙 {x.mn20.median()*100:+.0f}% | 60일 최고 중앙 {x.mx60.median()*100:+.0f}% | ~2021 {len(a)}건 PF {pf(a.ret):.2f} / 2022~ {len(b)}건 PF {pf(b.ret):.2f}")
