"""봇4 실제 목록: 상대강도 + 진입/청산 구조 최적화 (앞·뒤 절반 견고성 확인)."""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from bot4_streak import COST, OUT  # noqa: E402

px = pd.read_csv(OUT / "ohlcv.csv.gz", dtype={"code": str}, parse_dates=["date"]).sort_values(["code", "date"])
px["ret"] = px.groupby("code").close.pct_change()
mkt = px.groupby("date").ret.median().fillna(0)          # 동일가중 시장(중위수) 일간수익
mkt_idx = (1 + mkt).cumprod()
G = {c: x.reset_index(drop=True) for c, x in px.groupby("code")}
ep = pd.read_csv(OUT / "actual_episodes.csv", index_col=0, dtype={"code": str})


def rs(x, i0, i1):
    """구간 [i0, i1] 종목수익 - 시장수익"""
    if i0 < 0:
        return np.nan
    a = x.close[i1] / x.close[i0] - 1
    m = mkt_idx[x.date[i1]] / mkt_idx[x.date[i0]] - 1
    return a - m


feat = []
for j, e in ep.iterrows():
    x = G[e.code]
    d3 = int(e.d3)
    s = d3 - 2
    bi = np.where(x.date == pd.Timestamp(e.base_date))[0]
    bi = int(bi[0]) if len(bi) else d3 - int(e.d_plus)
    feat.append(dict(
        j=j,
        rs20_pre=rs(x, s - 1 - 20, s - 1),                 # 하락 시작 전 20일 시장대비
        rs_base_to_peak=rs(x, bi - 1, s - 1),               # 기준봉 전일 ~ 하락 시작 전
        rs60_pre=rs(x, s - 1 - 60, s - 1),
        streak_vs_mkt=rs(x, s - 1, d3),                     # 하락 3일간 시장대비 (음수 클수록 개별 하락)
    ))
ep = ep.join(pd.DataFrame(feat).set_index("j"))


def sim(x, d3, above, p):
    """p: entry('A','RULE','D3'), tp, sl(None or 음수), hold(최대 보유일), exit_up(첫 양봉 종가 청산), gap4(4일째 갭하락이면 2차 생략)"""
    o, h, l, c = (x[k].to_numpy(float) for k in ["open", "high", "low", "close"])
    n = len(c)
    down = lambda k: c[k] < c[k - 1]  # noqa: E731
    buys = []
    if p["entry"] == "RULE" and not above:
        if d3 + 1 >= n or not down(d3 + 1):
            return None
        buys = [d3 + 1]
    else:
        buys = [d3]
    can_add = p["entry"] in ("A", "RULE") and above or p["entry"] == "A"
    k = buys[-1] + 1
    last_buy_allowed = d3 + 1
    while True:
        if k >= n:
            return None  # 미청산
        avg = np.mean([c[b] for b in buys])
        tgt = avg * (1 + p["tp"])
        if p["sl"] is not None and l[k] <= avg * (1 + p["sl"]):  # 같은 봉에서 손절·익절 동시면 손절 우선
            px_ = min(o[k], avg * (1 + p["sl"]))
            return ("sl", px_, avg, len(buys))
        if h[k] >= tgt:
            return ("tp", max(tgt, 0), avg, len(buys))
        if can_add and len(buys) == 1 and k == last_buy_allowed and down(k):
            if not (p["gap4"] and o[k] < c[k - 1] * (1 - 0.0)):
                buys.append(k)
                k += 1
                continue
        held = k - buys[0]
        if p["exit_up"] and not down(k):
            return ("up", c[k], avg, len(buys))
        if held >= p["hold"]:
            return ("time", c[k], avg, len(buys))
        k += 1


def run(p, mask=None):
    out = []
    for j, e in ep.iterrows():
        if mask is not None and not mask.loc[j]:
            continue
        r = sim(G[e.code], int(e.d3), bool(e.above) if e.above == e.above else True, p)
        if r is None:
            continue
        out.append(dict(j=j, d3=e.d3_date, why=r[0], buys=r[3], ret=r[1] / r[2] - 1 - COST))
    return pd.DataFrame(out)


def st(d):
    if len(d) == 0:
        return dict(n=0)
    pnl = d.ret * d.buys
    g, l = pnl[pnl > 0].sum(), -pnl[pnl < 0].sum()
    w, ls = d.ret[d.ret > 0], d.ret[d.ret <= 0]
    return dict(n=len(d), win=round((d.ret > 0).mean(), 3), avg=round(d.ret.mean(), 4),
                avg_win=round(w.mean(), 4) if len(w) else 0, avg_loss=round(ls.mean(), 4) if len(ls) else 0,
                pf=round(g / l, 2) if l else 99, worst=round(d.ret.min(), 3))


if __name__ == "__main__":
    ep.to_csv(OUT / "actual_episodes_rs.csv", encoding="utf-8-sig")
    base = dict(entry="A", tp=0.06, sl=None, hold=2, exit_up=True, gap4=False)
    # 1) 상대강도 구간별 (현 구조)
    r0 = run(base).merge(ep, left_on="j", right_index=True)
    for col in ["rs20_pre", "rs_base_to_peak", "rs60_pre", "streak_vs_mkt"]:
        q = pd.qcut(r0[col], 4, duplicates="drop")
        print("--", col)
        print(pd.DataFrame({k: st(g) for k, g in r0.groupby(q, observed=True)}).T.to_string())
    # 2) 구조 그리드
    grid = []
    split = "2026-11-02"
    for entry, tp, sl, hold, exit_up, gap4 in itertools.product(
            ["A", "D3"], [0.04, 0.06, 0.08, 0.10, 0.15], [None, -0.05, -0.08, -0.12],
            [1, 2, 3, 5, 8], [True, False], [False, True]):
        if entry == "D3" and gap4:
            continue
        if exit_up and hold > 3:
            continue
        p = dict(entry=entry, tp=tp, sl=sl, hold=hold, exit_up=exit_up, gap4=gap4)
        d = run(p)
        if d.empty:
            continue
        a, b = d[d.d3 < split], d[d.d3 >= split]
        grid.append(p | {f"all_{k}": v for k, v in st(d).items()} | {f"h1_{k}": v for k, v in st(a).items() if k in ("n", "avg", "pf")}
                    | {f"h2_{k}": v for k, v in st(b).items() if k in ("n", "avg", "pf")})
    g = pd.DataFrame(grid)
    g.to_csv(OUT / "opt_grid.csv", index=False)
    g["min_pf"] = g[["h1_pf", "h2_pf"]].min(axis=1)
    pd.set_option("display.width", 250)
    print(g.sort_values("min_pf", ascending=False).head(25).to_string())
