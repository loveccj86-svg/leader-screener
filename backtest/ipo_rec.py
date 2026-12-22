"""추천 규칙 R = 10분할(−55~−65%) + 평단 +7% 지정가 전량 + 첫 매수 40거래일 안 못 닿으면 종가 정리 + 고점 −75% 종가 손절.
필터 C2 = −50% 닿은 뒤 첫 매수 전까지 저점 대비 종가 +10% 이상 반등이 이미 나왔으면 제외."""
import sys
import numpy as np, pandas as pd
from scipy import stats as st
sys.path.insert(0, "/mnt/project-files/backtest/renew")
import common as C
import ipo_cond as Q, ipo_broad as BR
from ipo_broad_run import feats
REC = dict(tp=[(0.07, 1.0)], tstop=40, stop=0.25)
P, F2 = C.P, C.F2
rng = np.random.default_rng(11)
def pf(x):
    x = np.asarray(x); w = x[x > 0].sum(); l = -x[x <= 0].sum(); return w / l if l > 0 else np.inf
rows = []
for e in BR.EV:
    f = feats(e)
    if not f: continue
    for nm, kw in (("R", REC), ("E", dict(tp=[(0.10, 1/3), (0.25, 1/3)], trail=0.20)), ("R무손절", dict(tp=[(0.07, 1.0)], tstop=40, stop=None)), ("R시간없음", dict(tp=[(0.07, 1.0)], stop=0.25))):
        r = Q.sim2(e, **kw)
        if r and r["out"] != "진행중":
            rows.append(dict(f, s=nm, out=r["out"], plan=r["plan"], inv=r["inv"], nf=r["nfill"], hold=r["i_exit"] - r["i_first"], name=e["name"]))
D = pd.DataFrame(rows); D["c2"] = D.rb_c < 0.10
D.to_csv(Q.L.R / "ipo_rec_results.csv", index=False)
L_ = []
L_.append(C.HDR)
for lab, m in (("핵심 급등주 · R 추천", D.core & (D.s == "R")), ("핵심 · R + C2 통과만", D.core & (D.s == "R") & D.c2), ("핵심 · R, C2 걸린 것(제외 대상)", D.core & (D.s == "R") & ~D.c2),
               ("핵심 · E (12/21)", D.core & (D.s == "E")), ("핵심 · R 손절 없음", D.core & (D.s == "R무손절")), ("핵심 · R 시간 정리 없음", D.core & (D.s == "R시간없음")),
               ("넓은 표본(급등 아닌 신규상장) · R", ~D.core & (D.s == "R")), ("넓은 · R + C2 통과", ~D.core & (D.s == "R") & D.c2), ("넓은 · E", ~D.core & (D.s == "E"))):
    L_.append(C.row(lab, C.stats(D[m].plan.values)))
L_.append("\n수익률 = 계획 금액(10칸) 대비. 투입 금액 대비 PF: " + " / ".join(f"{a} {F2(pf(D[m].inv))}" for a, m in (("핵심 R", D.core & (D.s == "R")), ("핵심 R+C2", D.core & (D.s == "R") & D.c2), ("넓은 R", ~D.core & (D.s == "R")))))
for lab, m in (("핵심 R", D.core & (D.s == "R")), ("넓은 R", ~D.core & (D.s == "R")), ("핵심 R+C2", D.core & (D.s == "R") & D.c2)):
    x = D[m]
    L_.append(f"- {lab} 기간별: " + " / ".join(f"{a}~{b-1} {len(y)}건 승률 {(y.plan>0).mean()*100:.0f}% PF {F2(pf(y.plan))}" for a, b in ((2015, 2020), (2020, 2023), (2023, 2027)) for y in [x[(x.yr >= a) & (x.yr < b)]]))
for lab, m in (("핵심 R", D.core & (D.s == "R")), ("핵심 R+C2", D.core & (D.s == "R") & D.c2), ("넓은 R", ~D.core & (D.s == "R"))):
    r = D[m].plan.values; n = len(r); w = int((r > 0).sum()); lo, hi = st.beta.ppf([.05, .95], 1 + w, 1 + n - w)
    bs = r[rng.integers(0, n, (10000, n))].mean(1)
    aw = r[r > 0].mean(); al = -r[r <= 0].mean(); p = w / n; k = p - (1 - p) / (aw / al)
    L_.append(f"- {lab}: 승률 {w}/{n} = {p*100:.0f}% (90% 범위 {lo*100:.0f}~{hi*100:.0f}%), 부트스트랩 1만 번 평균 하위 5% {P(np.percentile(bs,5),2)}, 평균 마이너스 확률 {(bs<0).mean()*100:.1f}%, 켈리 {k*100:.0f}% → 절반 {k/2*100:.0f}%")
out = D[D.core & (D.s == "R")].out.value_counts().to_dict(); L_.append(f"- 핵심 R 끝난 방식: {out}")
for nmx in ("티이엠씨", "엠아이큐브솔루션"):
    y = D[(D.name == nmx) & D.s.isin(["R", "E"])]
    L_.append(f"- {nmx}: " + " / ".join(f"{r.s} {r.out} 계획 대비 {P(r.plan)} (보유 {r.hold}일, C2 {'통과' if r.c2 else '제외'})" for r in y.itertuples()))
open(Q.L.R / "ipo_rec_math.md", "w").write("\n".join(L_)); print("\n".join(L_))
