"""수직 낙하 −85% 단타: 어떤 자리가 더 잘 튀나 (+10% 지정가, 20일, 손절 없음, 닿은 가격 매수)."""
import numpy as np, pandas as pd
from ipo_v85b import touches
from ipo_v85b_grid import trade, pf
rows = []
for e, j, P in [t for t in touches(0.85) if t[0]["vert"]]:
    S = e["S"]; o, h, l, c = S["o"], S["h"], S["l"], S["c"]
    r = trade(S, j, P, "limit", 0.10, 20, None)
    if not r: continue
    rn = trade(S, j, P, "next", 0.10, 20, None)
    rows.append(dict(name=e["name"], d=S["d"][j], ret=r[0], tp=r[1] == "tp", dd=r[2], retn=rn[0] if rn else np.nan,
        cl_vs_P=c[j] / P - 1, low_vs_P=l[j] / P - 1, gap=o[j] / c[j - 1] - 1, day_ret=c[j] / c[j - 1] - 1,
        pk_days=j - e["i_pk"], list_days=j, dd5=c[j] / c[max(0, j - 5)] - 1, delist=e["delist"], yr=S["d"][j][:4]))
D = pd.DataFrame(rows); D.to_csv("results_lh/ipo_v85b_feat.csv", index=False)
def show(lbl, m):
    for k, x in (("예", D[m]), ("아니오", D[~m])):
        print(f"  {lbl} {k}: {len(x)}건 +10% {x.tp.mean()*100:.0f}% PF {pf(x.ret):.2f} 평균 {x.ret.mean()*100:+.1f}% | 다음날 시가 PF {pf(x.retn.dropna()):.2f}")
show("2026년", D.yr == "2026")
show("닿은 날 종가가 −85% 가격 위", D.cl_vs_P > 0)
show("닿은 날 종가가 −85% 가격 +5% 위", D.cl_vs_P > 0.05)
show("닿은 날 저가가 −85%보다 5% 더 아래", D.low_vs_P < -0.05)
show("닿은 날 양봉(전일 대비 플러스)", D.day_ret > 0)
show("갭하락 −5% 이상", D.gap < -0.05)
show("고점부터 60일 안", D.pk_days <= 60)
show("상장 120일 안", D.list_days <= 120)
show("직전 5일 −30% 이상 급락", D.dd5 < -0.30)
print(D.sort_values("d")[["name", "d", "ret", "tp", "dd", "retn", "cl_vs_P", "low_vs_P", "day_ret", "pk_days", "list_days", "dd5"]].round(2).to_string())
