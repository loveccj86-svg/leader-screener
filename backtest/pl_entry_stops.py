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
    lh = None; done = {}; end = min(int(e.end), len(c) - 1)
    for k in range(int(e.i0) + 1, end + 1):
        if k <= int(e.ip) and h[k] >= h250[k - 1]:
            lh = k; done = {}; continue
        if lh is None: continue
        days = k - lh
        for nm, ln in lines.items():
            if nm in done or np.isnan(ln[k - 1]) or l[k] > ln[k - 1]: continue
            done[nm] = 1; lv = ln[k - 1]
            if nm == "기준선120":
                if days > 60: continue
                tr = [(.5, "lim", lv), (.5, "lim", lv * .95)]; base = lv
            else:
                tr = [(1, "close", k)]; base = c[k]
            for sl in [-0.05, -0.07, -0.10, -0.12, -0.15, -0.20, -0.25]:
                r, w = sim(o, h, l, c, k, tr, 0.10, base * (1 + sl), 20, cost)
                rows.append(dict(case=nm, m=ep["m"], sl=sl, ret=r, fill=w))
        pk = h[lh]
        if "DD" not in done and l[k] <= pk * (1 + s1):
            done["DD"] = 1
            ez = e240[k - 1] / pk - 1; zone = (1 + s3 - 0.03) <= 1 + ez <= (1 + s1 + 0.03)
            cls = ("테마형" if theme else "실적형")
            tr = [(.5, "lim", pk * (1 + s1)), (.5, "lim", pk * (1 + s3))]
            for sl in [-0.05, -0.10, -0.15, -0.20, -0.25]:
                r, w = sim(o, h, l, c, k, tr, 0.20, pk * (1 + s3) * (1 + sl), 120, cost)
                rows.append(dict(case="고점대비 " + cls, m=ep["m"], sl=sl, ret=r, fill=w))
                if theme and zone: rows.append(dict(case="테마형+240중첩", m=ep["m"], sl=sl, ret=r, fill=w))
R = pd.DataFrame(rows)
def st(g):
    f = g[g.fill > 0]; ra = f.ret / f.fill; r = g.ret
    pf = lambda x: x[x > 0].sum() / max(1e-9, -x[x < 0].sum())
    W=(ra>0).mean(); los=ra[ra<0]; win=ra[ra>0]
    return pd.Series({"n": len(f), "승률": W, "평단수익": ra.mean(), "PF": pf(r), "평균손실": los.mean(), "최악": ra.min(),
                      "켈리": W-(1-W)/(win.mean()/-los.mean()) if len(los) else np.nan})
print(R.groupby(["case","m","sl"]).apply(st, include_groups=False).round(3).to_string())
