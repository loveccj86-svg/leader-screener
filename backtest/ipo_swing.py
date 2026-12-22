"""국내 신규상장 급등→반토막: -55~-65% 10분할 + '윗꼬리 회전' 백테스트 (12/22 Jin).

질문: 반토막 뒤 -55~-65% 분할매수하면서 중간중간 윗꼬리로 크게 찌르는 반등을 먹을 수 있나.
전략
- E  : 12/21 추천 (평단 +10%·+25%에 1/3씩 지정가 익절, 나머지 1차 익절 뒤 -20% 트레일, 고점 -70% 종가 손절)
- B  : 평단 +20% 지정가 전량 (손절 없음)
- Gx : 꼬리 회전(칸별 지정가). 10칸(-55~-65%) 각자 체결가 +x% 지정가 매도 → 팔린 칸은 다음날부터 같은 자리에 다시 매수 대기.
       고점 -70% 종가 이탈 시 전량 손절·종료. 최대 2년 뒤 남은 물량 종가 정리. 산 날 같은 칸 매도 금지(장중 순서 모름 → 보수적).
       매도가 = max(목표가, 시가)(시가가 목표 위로 뜨면 시가 체결).
- Gx종가: 같은데 매도를 '종가가 목표 이상'일 때 종가로 (꼬리 못 먹는 경우 비교).
수익률 = 계획 금액(10칸) 대비 손익. E·B도 같은 기준으로 다시 계산해 비교. 왕복 비용 0.23%.
"""
import sys
import numpy as np
import pandas as pd
from scipy import stats as st
sys.path.insert(0, "/mnt/project-files/backtest/renew")
import common as C
import lh_ladder2 as L

COST = L.COST


def grid(e, g=0.15, stop=0.30, close_sell=False, maxd=504, log=False):
    X = e["S"]; o, h, l, c = X["o"], X["h"], X["l"], X["c"]; n = len(c)
    pk = e["peak"]; lv = pk * L.LV; i0 = e["i0"]
    held = np.zeros(10); bp = np.zeros(10); bday = -np.ones(10, int); sold_day = -np.ones(10, int)
    pnl = 0.0; nb = 0; ns = 0; wick = 0; first = None; mk = []; used = 0.0; maxused = 0.0
    end_i = min(n, i0 + maxd) - 1
    for i in range(i0, end_i + 1):
        # 매수
        for k in range(10):
            if held[k] == 0 and sold_day[k] != i and l[i] <= lv[k]:
                p = min(lv[k], o[i]); held[k] = 1 / p; bp[k] = p; bday[k] = i; nb += 1
                first = i if first is None else first
                if log: mk.append((i, f"B{k+1}", p))
        if first is None:
            continue
        # 손절 우선
        if stop and c[i] <= pk * stop:
            for k in range(10):
                if held[k] > 0:
                    pnl += held[k] * c[i] - 1 - COST; held[k] = 0
            if log: mk.append((i, "손절", c[i]))
            return dict(out="손절", pnl=pnl, nb=nb, ns=ns, wick=wick, i_first=first, i_exit=i, mk=mk)
        # 매도
        for k in range(10):
            if held[k] > 0 and bday[k] != i:
                tgt = bp[k] * (1 + g)
                if close_sell:
                    hit = c[i] >= tgt; p = c[i]
                else:
                    hit = h[i] >= tgt; p = max(tgt, o[i])
                if hit:
                    pnl += held[k] * p - 1 - COST; held[k] = 0; sold_day[k] = i; ns += 1
                    if not close_sell and c[i] < tgt:
                        wick += 1
                    if log: mk.append((i, f"S{k+1}", p))
    live = i0 + maxd > n
    for k in range(10):
        if held[k] > 0:
            pnl += held[k] * c[end_i] - 1 - COST; held[k] = 0
    if first is None:
        return None
    if log: mk.append((end_i, "정리", c[end_i]))
    return dict(out="진행중" if live else "만기", pnl=pnl, nb=nb, ns=ns, wick=wick, i_first=first, i_exit=end_i, mk=mk)


def plan_ret(r):
    """E/B 결과를 계획 금액(10칸) 대비로."""
    return (r["cout"] * (1 - COST) - r["cin"]) / 10


S = L.load_sets()["IPO"]
meta = pd.read_csv(L.B / "results_b4/meta.csv", dtype={"code": str}).set_index("code")
ix = pd.read_parquet(L.B / "results_b4/idx.parquet")
IDX = {t: ix[ix.tk == t].set_index("date").Close.sort_index() for t in ("^KS11", "^KQ11")}


def above200(e, i):
    s = IDX["^KQ11"] if str(meta.market.get(e["tk"], "")).upper().startswith("KOSDAQ") else IDX["^KS11"]
    s2 = s[s.index <= pd.Timestamp(e["S"]["d"][i])]
    return bool(len(s2) > 200 and s2.iloc[-1] > s2.iloc[-200:].mean())


VAR = {}
for g in (0.10, 0.15, 0.20, 0.30):
    VAR[f"G{int(g*100)}"] = dict(g=g)
    VAR[f"G{int(g*100)}종가"] = dict(g=g, close_sell=True)
VAR["G15무손절"] = dict(g=0.15, stop=None)
VAR["G20무손절"] = dict(g=0.20, stop=None)


def run():
    rows = []
    for e in S:
        rE = L.sim(e, **L.STR["E"][1]); rB = L.sim(e, **L.STR["B"][1]); rA = L.sim(e)
        if rE is None:
            continue
        ab = above200(e, rE["i_first"])
        base = dict(key=e["key"], name=e["name"], yr=int(str(e["S"]["d"][rE["i_first"]])[:4]), above=ab)
        for nm, r in (("E", rE), ("B", rB), ("A", rA)):
            rows.append(dict(base, s=nm, out=r["out"], ret=plan_ret(r), ret_in=r["cout"] / r["cin"] * (1 - COST) - 1, nb=r["nfill"], ns=0, wick=0, hold=r["i_exit"] - r["i_first"]))
        for nm, kw in VAR.items():
            r = grid(e, **kw)
            rows.append(dict(base, s=nm, out=r["out"], ret=r["pnl"] / 10, ret_in=np.nan, nb=r["nb"], ns=r["ns"], wick=r["wick"], hold=r["i_exit"] - r["i_first"]))
    return pd.DataFrame(rows)


def pf(r):
    w = r[r > 0].sum(); lo = -r[r <= 0].sum()
    return w / lo if lo > 0 else np.inf


if __name__ == "__main__":
    D = run()
    D.to_csv(L.R / "ipo_swing_results.csv", index=False)
    Z = D[D.out != "진행중"]
    print("events", D.key.nunique(), "done", Z.key.nunique())
    for s, g in Z.groupby("s", sort=False):
        o = C.stats(g.ret.values)
        print(f"{s:10s} n{o['n']} win {o['win']:.2f} PF {o['pf']:.2f} exp {o['exp']:+.3f} med {o['med']:+.3f} pf2 {C.F2(o['pf2'])} worst {o['worst']:+.2f} | 매수 {g.nb.mean():.1f} 매도 {g.ns.mean():.1f} 꼬리만 {g.wick.sum()}/{g.ns.sum()} | 위 {pf(g[g.above].ret):.2f}({g.above.sum()}) 아래 {pf(g[~g.above].ret):.2f}")
