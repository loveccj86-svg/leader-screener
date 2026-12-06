"""고점(마지막 신고가) 이후 신호일 전까지 이미 나온 반등 크기 vs 성과 (DD50/DD55/KJ120 첫 이탈)"""
import numpy as np, pandas as pd
from pl_signals import OUT, load, indicators
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 400)
S = pd.read_csv(OUT / "pl_signals.csv.gz"); S["cond"] = S.cond.astype(str)
S["cost"] = S.m.map({"KR": 0.0023, "US": 0.001})
S = S[S.cond.isin(["DD50", "DD55", "KJ120"]) & (S.n == 1)].copy()
L, px, sh = load()
G = {t: g for t, g in px.groupby("ticker")}
cache = {}
feat = []
for r in S.itertuples():
    ep = L[r.ep]
    if r.ep not in cache:
        cache[r.ep] = indicators(G[ep["tk"]], ep["m"] == "US")
    d = cache[r.ep]
    h, l, c = d.High.to_numpy(), d.Low.to_numpy(), d.Close.to_numpy()
    k = int(r.k); lh = k - int(r.days_from_high)
    seg = slice(lh, k)                      # 마지막 신고가 ~ 신호 전날
    hh = h[seg]; P = lh + int(np.argmax(hh)); pk = h[P]
    best = 0.0; best_ret = 0.0; best_cl = 0.0; legs10 = legs20 = 0
    mn = l[P]; mnc = c[P]; armed10 = armed20 = True
    for t in range(P + 1, k):
        mn = min(mn, l[t]); mnc = min(mnc, c[t])
        b = h[t] / mn - 1
        if b > best:
            best = b; best_ret = (h[t] - mn) / (pk - mn) if pk > mn else 0
        best_cl = max(best_cl, c[t] / mnc - 1)
    # 반등 횟수: 직전 저점 대비 +X% 반등을 한 번의 다리로 세고, 새 저점이 나오면 재무장
    for X, nm in [(0.10, "legs10"), (0.20, "legs20")]:
        cnt = 0; lo = l[P]; got = False
        for t in range(P + 1, k):
            if l[t] < lo:
                lo = l[t]; got = False
            if not got and h[t] / lo - 1 >= X:
                cnt += 1; got = True
        feat.append if False else None
        if nm == "legs10": legs10 = cnt
        else: legs20 = cnt
    # 반등 직전까지의 낙폭 (그 저점이 고점 대비 얼마였나)
    feat.append(dict(idx=r.Index, pre_bounce=best, pre_retr=best_ret, pre_bounce_cl=best_cl,
                     legs10=legs10, legs20=legs20, days_pk=k - P))
F = pd.DataFrame(feat).set_index("idx"); S = S.join(F)

def stats(g, tp, hold):
    g = g[g[f"c{hold}"].notna()]
    if len(g) < 8: return pd.Series({"n": len(g)})
    r = np.where(g[f"up{hold}"] >= tp, tp, g[f"c{hold}"]) - g.cost
    r = pd.Series(r)
    return pd.Series({"n": len(g), "승률": (r > 0).mean(), "평균": r.mean(),
                      "PF": r[r > 0].sum() / max(1e-9, -r[r < 0].sum()), "MAE중위": g[f"mae{hold}"].median()})
cfg = {"DD50": (0.20, 60), "DD55": (0.20, 60), "KJ120": (0.10, 20)}
S["b_bounce"] = pd.cut(S.pre_bounce, [-1, .10, .20, .30, .50, 99], labels=["<10%", "10~20", "20~30", "30~50", "50%+"])
S["b_retr"] = pd.cut(S.pre_retr, [-1, .236, .382, .5, .618, 99], labels=["<23.6%", "23.6~38.2", "38.2~50", "50~61.8", "61.8%+"])
S["b_legs"] = S.legs20.clip(upper=2).map({0: "0회", 1: "1회", 2: "2회+"})
for cond, (tp, hd) in cfg.items():
    g = S[S.cond == cond]
    for col in ["b_bounce", "b_retr", "b_legs"]:
        print(f"\n===== {cond} 첫 신호 · {col} (TP+{int(tp*100)}% {hd}일)")
        print(g.groupby(["m", col], observed=True).apply(lambda x: stats(x, tp, hd), include_groups=False).round(3).to_string())
    print(f"\n{cond} 분포:", g.groupby("m").pre_bounce.describe(percentiles=[.25, .5, .75]).round(3).to_string())
# 조합: 되돌림 50% 미만 + 20% 반등 0~1회
S["clean"] = (S.pre_retr < 0.5)
for cond, (tp, hd) in cfg.items():
    g = S[S.cond == cond]
    print(f"\n===== {cond} 되돌림 50% 미만 여부")
    print(g.groupby(["m", "clean"]).apply(lambda x: stats(x, tp, hd), include_groups=False).round(3).to_string())
S.to_csv(OUT / "pl_prebounce.csv.gz", index=False)
