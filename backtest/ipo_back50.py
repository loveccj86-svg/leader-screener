"""Jin 12/22 20:28: −50%~−55%(−50% 가격 기준 −10%) 10분할 매수, −50% 가격으로 돌아오면 익절. 시간 정리·손절 변형."""
import numpy as np, pandas as pd
import ipo_broad as BR
COST = 0.0023
F = pd.read_csv("results_lh/ipo_feat50.csv").set_index("key")
def sim(e, tgt_mult=1.0, tstop=None, stop=None, start_next=False, maxd=504):
    X = e["S"]; o, h, l, c = X["o"], X["h"], X["l"], X["c"]; n = len(c); pk = e["peak"]
    P = pk * 0.5; lv = np.linspace(P, P * 0.9, 10); tgt = P * tgt_mult
    i0 = e["i0"] if start_next else e["i0"] - 1
    filled = np.zeros(10, bool); sh = 0; cin = 0; first = None
    for i in range(i0, min(n, i0 + maxd)):
        new = False
        for k in range(10):
            if not filled[k] and l[i] <= lv[k]:
                p = min(lv[k], o[i]); filled[k] = True; sh += 1 / p; cin += 1; new = True; first = i if first is None else first
        if first is None: continue
        if stop and c[i] <= pk * stop: return dict(out="손절", plan=(sh * c[i] * (1 - COST) - cin) / 10, inv=sh * c[i] * (1 - COST) / cin - 1, nf=int(filled.sum()), hold=i - first)
        if not new and h[i] >= tgt:
            px = max(tgt, o[i]); return dict(out="익절", plan=(sh * px * (1 - COST) - cin) / 10, inv=sh * px * (1 - COST) / cin - 1, nf=int(filled.sum()), hold=i - first)
        if tstop and i - first >= tstop: return dict(out="시간", plan=(sh * c[i] * (1 - COST) - cin) / 10, inv=sh * c[i] * (1 - COST) / cin - 1, nf=int(filled.sum()), hold=i - first)
    if first is None: return None
    j = min(n, i0 + maxd) - 1
    return dict(out="진행중" if i0 + maxd > n else "만기", plan=(sh * c[j] * (1 - COST) - cin) / 10, inv=sh * c[j] * (1 - COST) / cin - 1, nf=int(filled.sum()), hold=j - first)
V = {"−50% 가격 익절, 손절·시간 없음": dict(), "−50% 익절 + 40일 정리": dict(tstop=40), "−50% 익절 + 40일 + 고점 −75% 손절": dict(tstop=40, stop=0.25),
     "−50% 익절 + 20일 정리": dict(tstop=20), "참고: −50% 가격 +5% 익절 + 40일": dict(tgt_mult=1.05, tstop=40), "참고: −50% 가격 +10% 익절 + 40일": dict(tgt_mult=1.10, tstop=40)}
rows = []
for e in BR.EV:
    f = F.loc[e["key"]]; vert = f.days_pk_hit < 5 or f.big >= 0.3
    for nm, kw in V.items():
        r = sim(e, **kw)
        if r and r["out"] != "진행중": rows.append(dict(r, v=nm, core=e["core"], yr=int(f.yr), vert=vert, up=f.hit_close >= 0))
D = pd.DataFrame(rows); D.to_csv("results_lh/ipo_back50.csv", index=False)
def pf(x):
    w = x[x > 0].sum(); l = -x[x <= 0].sum(); return w / l if l > 0 else np.inf
for core in (True, False):
    for lab, m in (("전체", lambda x: x), ("수직 낙하·장대 음봉 제외", lambda x: x[~x.vert])):
        print("== " + ("핵심 급등주" if core else "넓은 표본") + " / " + lab)
        for nm in V:
            x = m(D[(D.core == core) & (D.v == nm)])
            w = x[x.plan > 0]; L = x[x.plan <= 0]
            print(f"  {nm}: {len(x)}건 승률 {(x.plan>0).mean()*100:.0f}% PF {pf(x.plan):.2f} 기대 {x.plan.mean()*100:+.2f}% (이긴 평균 {w.plan.mean()*100:+.2f}% 진 평균 {L.plan.mean()*100:+.2f}%) 투입대비 이긴 평균 {w.inv.mean()*100:+.1f}% | 평균 체결 {x.nf.mean():.1f}칸 · 보유 중앙 {x.hold.median():.0f}일 | 끝: {x.out.value_counts().to_dict()} | 2023~ PF {pf(x[x.yr>=2023].plan):.2f}")
