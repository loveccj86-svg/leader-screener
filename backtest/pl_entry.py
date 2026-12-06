"""4가지 매매별 매수 방식 비교 (과거 주도주, 신고가마다 재무장해 '첫 이탈'만)
1) 52주 신고가 후 EMA20 / EMA60 첫 이탈  2) 기준선120 첫 이탈  3) 고점대비 첫 -50%(실적)/-55%(테마) 진입  4) 3) 중 EMA240이 구간 안
청산: 평단 기준 익절(선 +10%, 고점대비 +20%) 또는 손절(선: 첫 매수가 -15%, 고점대비: 실적 고점×0.36 / 테마 고점×0.34). 기간청산 없음(최대 250봉).
미체결 분할 주문은 선 20봉 / 고점대비 120봉 뒤 취소. 수익률은 '계획 비중 전체' 기준(미체결분은 0%)과 '체결분 평단' 기준 둘 다."""
import numpy as np, pandas as pd
from pl_signals import OUT, load, indicators
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 400)
L, px, sh = load(); G = {t: g for t, g in px.groupby("ticker")}
M = pd.read_csv(OUT / "pl_meta.csv")
CLS = pd.read_csv(OUT / "pl_signals.csv.gz", usecols=["ep", "cls"]).drop_duplicates("ep").set_index("ep").cls.to_dict()
MAXH = 250

def sim(o, h, l, c, k, tr, tp, stop, cancel, cost):
    """tr: list of (w, kind, val). kind lim=고정가, dyn=배열(전날 값), close=특정일 종가, closeif=(일, 조건)"""
    n = len(c); filled = [None] * len(tr)
    for i in range(k, min(n, k + MAXH + 1)):
        for j, (w, kind, v) in enumerate(tr):
            if filled[j] is not None or i - k > cancel: continue
            if kind == "lim" and l[i] <= v: filled[j] = min(o[i], v)
            elif kind == "dyn" and i > 0 and l[i] <= v[i - 1] and v[i - 1] > stop: filled[j] = min(o[i], v[i - 1])
        fw = [(w, p) for (w, _, _), p in zip(tr, filled) if p is not None]
        if fw:
            W = sum(w for w, _ in fw); avg = sum(w * p for w, p in fw) / W
            if l[i] <= stop:
                ex = min(o[i], stop)
                return sum(w * (ex / p - 1 - cost) for w, p in fw), W
            if h[i] >= avg * (1 + tp) and i > k:
                return sum(w * (avg * (1 + tp) / p - 1 - cost) for w, p in fw), W
        for j, (w, kind, v) in enumerate(tr):
            if filled[j] is None and kind == "close" and v == i: filled[j] = c[i]
            if filled[j] is None and kind == "closeif" and v[0] == i and v[1]: filled[j] = c[i]
        if all(f is None for f in filled) and all(kind in ("close", "closeif") and (v if kind == "close" else v[0]) < i for _, kind, v in tr):
            return 0.0, 0.0
    fw = [(w, p) for (w, _, _), p in zip(tr, filled) if p is not None]
    if not fw: return 0.0, 0.0
    j = min(n - 1, k + MAXH)
    return sum(w * (c[j] / p - 1 - cost) for w, p in fw), sum(w for w, _ in fw)

rows = []
for e in M.itertuples():
    ep = L[e.ep]; us = ep["m"] == "US"; cost = 0.001 if us else 0.0023
    d = indicators(G[ep["tk"]], us)
    o, h, l, c = (d[x].to_numpy(float) for x in ["Open", "High", "Low", "Close"])
    h250 = d.h250.to_numpy(); theme = CLS.get(e.ep) == "테마"
    lines = {"EMA20": d.ema20.to_numpy(), "EMA60": d.e60.to_numpy(), "기준선120": d.kj.to_numpy()}
    e240 = d.ema240.to_numpy()
    s1, s2, s3 = (-0.55, -0.575, -0.60) if theme else (-0.50, -0.55, -0.60)
    lh = None; done = {}
    end = min(int(e.end), len(c) - 1)
    for k in range(int(e.i0) + 1, end + 1):
        if k <= int(e.ip) and h[k] >= h250[k - 1]:
            lh = k; done = {}; continue
        if lh is None: continue
        days = k - lh
        for nm, ln in lines.items():
            if nm in done or np.isnan(ln[k - 1]) or l[k] > ln[k - 1]: continue
            done[nm] = 1; lv = ln[k - 1]; stop = lv * 0.85; nxt = k + 1 < len(c) and c[k + 1] > c[k]
            sch = {"A 전량@선": [(1, "lim", lv)],
                   "B 2분할 선/-5%": [(.5, "lim", lv), (.5, "lim", lv * .95)],
                   "C 3분할 선/-5/-10%": [(1/3, "lim", lv), (1/3, "lim", lv * .95), (1/3, "lim", lv * .90)],
                   "D 이탈일 종가 전량": [(1, "close", k)],
                   "E 다음날 양봉 확인 종가": [(1, "closeif", (k + 1, nxt))],
                   "F 선 50% + 다음날 양봉 50%": [(.5, "lim", lv), (.5, "closeif", (k + 1, nxt))]}
            for s, tr in sch.items():
                r, w = sim(o, h, l, c, k, tr, 0.10, stop, 20, cost)
                rows.append(dict(case=nm, m=ep["m"], ep=e.ep, days=days, sch=s, ret=r, fill=w))
        pk = h[lh]
        if "DD" not in done and l[k] <= pk * (1 + s1):
            done["DD"] = 1; stop = pk * (0.34 if theme else 0.36)
            ez = e240[k - 1] / pk - 1; zone = (1 + s3 - 0.03) <= 1 + ez <= (1 + s1 + 0.03)
            cls = "테마형" if theme else "실적형"
            sch = {"A 3분할": [(1/3, "lim", pk * (1 + s1)), (1/3, "lim", pk * (1 + s2)), (1/3, "lim", pk * (1 + s3))],
                   "B 2분할 1차/3차": [(.5, "lim", pk * (1 + s1)), (.5, "lim", pk * (1 + s3))],
                   "C 1차 전량": [(1, "lim", pk * (1 + s1))],
                   "D 2차 전량": [(1, "lim", pk * (1 + s2))],
                   "E 3차 전량": [(1, "lim", pk * (1 + s3))],
                   "F 1차 50% + EMA240 50%": [(.5, "lim", pk * (1 + s1)), (.5, "dyn", e240)],
                   "G EMA240 전량": [(1, "dyn", e240)]}
            for s, tr in sch.items():
                r, w = sim(o, h, l, c, k, tr, 0.20, stop, 120, cost)
                rows.append(dict(case="고점대비 " + cls, m=ep["m"], ep=e.ep, days=days, sch=s, ret=r, fill=w, zone=zone, ez=ez))
R = pd.DataFrame(rows); R.to_csv(OUT / "pl_entry.csv.gz", index=False)
def st(g):
    r = g.ret; f = g[g.fill > 0]; ra = f.ret / f.fill
    pf = lambda x: x[x > 0].sum() / max(1e-9, -x[x < 0].sum())
    return pd.Series({"n": len(g), "체결률": (g.fill > 0).mean(), "평균체결비중": g.fill.mean(), "승률": (ra > 0).mean(),
                      "평단수익": ra.mean(), "계좌기여": r.mean(), "PF": pf(r), "최악": r.min()})
for case in ["EMA20", "EMA60", "기준선120"]:
    g = R[R.case == case]
    print(f"\n===== {case} 첫 이탈 (신고가 60일 안)")
    print(g[g.days <= 60].groupby(["m", "sch"]).apply(st, include_groups=False).round(3).to_string())
    if (g.days > 60).sum() > 50:
        print(f"--- {case} 신고가 60일 초과")
        print(g[g.days > 60].groupby(["m", "sch"]).apply(st, include_groups=False).round(3).to_string())
for cls in ["실적형", "테마형"]:
    g = R[R.case == "고점대비 " + cls]
    print(f"\n===== 고점대비 {cls} 전체")
    print(g[~g.sch.str.contains("EMA240")].groupby(["m", "sch"]).apply(st, include_groups=False).round(3).to_string())
    print(f"--- {cls} EMA240 구간 안")
    print(g[g.zone == True].groupby(["m", "sch"]).apply(st, include_groups=False).round(3).to_string())
    print(f"--- {cls} EMA240 구간 아래(아직 한참 밑)")
    gg = g[(g.zone == False) & (g.ez < (-0.63 if True else 0))]
    print(gg[~gg.sch.str.contains("EMA240")].groupby(["m", "sch"]).apply(st, include_groups=False).round(3).to_string())
