import sys
import numpy as np, pandas as pd
from scipy import stats as st
sys.path.insert(0, "/mnt/project-files/backtest/renew")
import common as C
from ipo_zone import ZN
P, F2 = C.P, C.F2
D = pd.read_csv("results_lh/ipo_zone_results.csv")
rng = np.random.default_rng(5)
def pf(x):
    x = np.asarray(x); w = x[x > 0].sum(); l = -x[x <= 0].sum(); return w / l if l > 0 else np.inf
L_ = []
for core, lab in ((True, "급등 신규상장주(핵심)"), (False, "넓은 표본(급등 아닌 신규상장)")):
    L_.append(f"\n### {lab} — 청산 R(+7% 전량·40일 정리·고점 −75% 손절)\n"); L_.append(C.HDR)
    for z in ZN:
        g = D[(D.core == core) & (D.z == z) & (D.x == "R")]
        L_.append(C.row(ZN[z], C.stats(g.plan.values)))
    L_.append("")
    for z in ZN:
        g = D[(D.core == core) & (D.z == z) & (D.x == "R")]
        per = " / ".join(f"{a}~{b-1} {len(y)}건 PF {F2(pf(y.plan))}" for a, b in ((2015, 2020), (2020, 2023), (2023, 2027)) for y in [g[(g.yr >= a) & (g.yr < b)]])
        n = len(g); w = int((g.plan > 0).sum()); lo, hi = st.beta.ppf([.05, .95], 1 + w, 1 + n - w)
        bs = g.plan.values[rng.integers(0, n, (10000, n))].mean(1)
        L_.append(f"- {z}: 평균 체결 {g.nf.mean():.1f}칸, 투입 대비 PF {F2(pf(g.inv))}, 진 거래 평균 {P(g[g.plan<=0].plan.mean())}, 승률 90% 범위 {lo*100:.0f}~{hi*100:.0f}%, 부트스트랩 평균 하위 5% {P(np.percentile(bs,5),2)} · {per}")
    L_.append("\n청산별 PF(계획 대비) — " + "; ".join(f"{z}: " + ", ".join(f"{x} {F2(pf(D[(D.core==core)&(D.z==z)&(D.x==x)].plan))}" for x in ("R", "R10_40", "R7_60", "R7_20", "R5_40", "B10", "E", "A1y")) for z in ZN))
    g = D[(D.core == core) & (D.x == "R") & (D.z.isin(["Z55_10", "OLD55_65"]))]
    L_.append("\n이미 반등(C2: −50% 뒤 저점 대비 종가 +10%↑) 빼면 — " + "; ".join(f"{z}: 통과 {len(y[y.rb_c<.1])}건 PF {F2(pf(y[y.rb_c<.1].plan))} / 걸린 것 {len(y[y.rb_c>=.1])}건 PF {F2(pf(y[y.rb_c>=.1].plan))}" for z in ("Z55_10", "OLD55_65") for y in [g[g.z == z]]))
open("results_lh/ipo_zone_math.md", "w").write("\n".join(L_)); print("\n".join(L_))
