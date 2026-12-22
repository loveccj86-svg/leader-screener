"""Jin 12/22 16:56 정의: 고점 대비 -50% 또는 -55% 첫 도달 가격부터 그 가격 기준 -10%(또는 -15%)까지 10분할. 기존 고점 대비 -55~-65%와 비교.
매수는 -50% 첫 터치일부터(지정가가 걸려 있었다고 봄). 산 날 익절 안 함."""
import sys
import numpy as np, pandas as pd
from scipy import stats as st
sys.path.insert(0, "/mnt/project-files/backtest/renew")
import common as C
import ipo_cond as Q, ipo_broad as BR
from ipo_broad_run import feats
ZONES = {"Z50_10": (0.50, 0.10), "Z50_15": (0.50, 0.15), "Z55_10": (0.45, 0.10), "Z55_15": (0.45, 0.15), "OLD55_65": None}
ZN = {"Z50_10": "−50%부터 그 가격 −10%까지 (고점 −50~−55%)", "Z50_15": "−50%부터 −15%까지 (고점 −50~−57.5%)", "Z55_10": "−55%부터 −10%까지 (고점 −55~−59.5%)",
      "Z55_15": "−55%부터 −15%까지 (고점 −55~−61.75%)", "OLD55_65": "기존: 고점 −55~−65%"}
def lvls(z):
    if ZONES[z] is None: return np.linspace(0.45, 0.35, 10)
    s, w = ZONES[z]; return np.linspace(s, s * (1 - w), 10)
EXITS = {"R": dict(tp=[(0.07, 1.0)], tstop=40, stop=0.25), "R무손절": dict(tp=[(0.07, 1.0)], tstop=40, stop=None),
         "B10": dict(tp=[(0.10, 1.0)], stop=0.25), "E": dict(tp=[(0.10, 1/3), (0.25, 1/3)], trail=0.20, stop=0.25),
         "R10_40": dict(tp=[(0.10, 1.0)], tstop=40, stop=0.25), "R7_60": dict(tp=[(0.07, 1.0)], tstop=60, stop=0.25), "R7_20": dict(tp=[(0.07, 1.0)], tstop=20, stop=0.25),
         "R5_40": dict(tp=[(0.05, 1.0)], tstop=40, stop=0.25), "A1y": dict(tstop=252, stop=None)}
if __name__ == "__main__":
    rows = []
    for e in BR.EV:
        f = feats(e) or {}
        for z in ZONES:
            for x, kw in EXITS.items():
                r = Q.sim2(e, **kw, lv=lvls(z), start=e["i0"] - 1)
                if r is None or r["out"] == "진행중": continue
                rows.append(dict(key=e["key"], name=e["name"], core=e["core"], z=z, x=x, out=r["out"], plan=r["plan"], inv=r["inv"], nf=r["nfill"],
                                 hold=r["i_exit"] - r["i_first"], yr=int(e["S"]["d"][r["i_first"]][:4]), rb_c=f.get("rb_c", np.nan)))
    D = pd.DataFrame(rows); D.to_csv(Q.L.R / "ipo_zone_results.csv", index=False)
    def pf(x):
        w = x[x > 0].sum(); l = -x[x <= 0].sum(); return w / l if l > 0 else np.inf
    for core in (True, False):
        print("== 핵심 급등주" if core else "== 넓은 표본")
        for z in ZONES:
            print(" ", z, " | ".join(f"{x} {len(g)} w{(g.plan>0).mean():.2f} PF{pf(g.plan):.2f} exp{g.plan.mean()*100:+.2f}" for x in ["R", "R무손절", "R10_40", "R7_60", "B10", "E", "A1y"] for g in [D[(D.core == core) & (D.z == z) & (D.x == x)]]))
