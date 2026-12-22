"""−50% 터치일 종가에 알 수 있는 조건으로 −50% 시작(Z50_10) 또는 −55% 시작(Z55_10) 고르기. 청산 R. 조건 맞으면 다음날부터 −50% 지정가."""
import numpy as np, pandas as pd
import ipo_broad as BR, ipo_cond as Q
from ipo_zone import lvls
from ipo_rec import REC
F = pd.read_csv(Q.L.R / "ipo_feat50.csv").set_index("key")
def pf(x):
    x = np.asarray(x); w = x[x > 0].sum(); l = -x[x <= 0].sum(); return w / l if l > 0 else np.inf
CONDS = {
 "종가 −50% 위 마감": lambda f: f.hit_close >= 0,
 "종가 −50% 위 + 급락 아님(고점→−50% 5일+)": lambda f: f.hit_close >= 0 and f.days_pk_hit >= 5,
 "종가 −50% 위 + 급락 아님 + 큰 음봉(고점 30%+) 없음": lambda f: f.hit_close >= 0 and f.days_pk_hit >= 5 and f.big < 0.3,
 "급락 아님 + 큰 음봉 없음": lambda f: f.days_pk_hit >= 5 and f.big < 0.3,
 "터치일 양봉/상승 마감": lambda f: f.hit_day >= 0,
}
rows = []
for e in BR.EV:
    f = F.loc[e["key"]]
    r50a = Q.sim2(e, **REC, lv=lvls("Z50_10"), start=e["i0"])        # 다음날부터 −50% 지정가
    r55 = Q.sim2(e, **REC, lv=lvls("Z55_10"), start=e["i0"] - 1)
    for nm, fn in CONDS.items():
        ok = bool(fn(f))
        rows.append(dict(key=e["key"], core=e["core"], yr=f.yr, cond=nm, ok=ok,
                         z50=None if (r50a is None or r50a["out"] == "진행중") else r50a["plan"],
                         z55=None if (r55 is None or r55["out"] == "진행중") else r55["plan"]))
D = pd.DataFrame(rows)
for core in (True, False):
    print("== 핵심" if core else "== 넓은")
    for nm in CONDS:
        x = D[(D.core == core) & (D.cond == nm)]
        for per, m in (("전체", x.yr > 0), ("~2020", x.yr <= 2020), ("2021~", x.yr >= 2021)):
            y = x[m]
            a = y[y.ok].z50.dropna(); b = y[y.ok].z55.dropna(); c = y[~y.ok].z55.dropna(); c50 = y[~y.ok].z50.dropna()
            sw = pd.concat([a, c]); base = y.z55.dropna()
            print(f"  {nm} [{per}] 조건O {y.ok.sum()}건: Z50 PF {pf(a):.2f} 승{(a>0).mean():.2f} / 같은 종목 Z55 {pf(b):.2f} ({len(b)}건) | 조건X: Z55 {pf(c):.2f} Z50 {pf(c50):.2f} | 바꿔쓰기 {pf(sw):.2f} 기대{sw.mean()*100:+.2f}% vs 늘 Z55 {pf(base):.2f} 기대{base.mean()*100:+.2f}%")
