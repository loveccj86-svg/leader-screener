import pandas as pd, numpy as np, sys
T = pd.read_csv("results_ns/trades.csv", dtype={"code": str}, parse_dates=["date"])
T = T[T.c1.notna()]
def st(x, col):
    v = x[col].dropna()
    w, l = v[v > 0], v[v <= 0]
    pf = w.sum() / -l.sum() if l.sum() < 0 else np.nan
    return dict(n=len(v), avg=v.mean(), med=v.median(), win=(v > 0).mean(), pf=pf, rr=(w.mean() / -l.mean()) if len(l) and len(w) else np.nan)
def row(lab, x):
    o = {"그룹": lab, "n": len(x)}
    for c, nm in [("gap1", "시가"), ("ret1", "종가1"), ("ret3", "3일"), ("ret5", "5일")]:
        s = st(x, c); o[nm] = f"{s['avg']*100:+.1f}/{s['win']*100:.0f}%/PF{s['pf']:.2f}"
    o["다음날고가"] = f"{x.hi1.mean()*100:+.1f}"
    o["고가+10%"] = f"{(x.hi1>=0.10).mean()*100:.0f}%"
    o["연상"] = f"{x.next_up.mean()*100:.0f}%"
    o["5일최저"] = f"{x.mn5r.median()*100:+.1f}"
    return o
G = {}
lead = T.rk == 1
G["새테마 대장(종가)"] = T[(T.grp == "새테마") & lead]
G["새테마 대장 상한가마감"] = T[(T.grp == "새테마") & lead & T.up]
G["새테마 대장 상한가X"] = T[(T.grp == "새테마") & lead & ~T.up]
G["새테마 2~3등"] = T[(T.grp == "새테마") & T.rk.between(2, 3)]
G["새테마 전체 +10%↑"] = T[(T.grp == "새테마") & (T.r >= 0.10)]
G["새테마 상한가마감 전체"] = T[(T.grp == "새테마") & T.up]
G["진행테마 대장"] = T[(T.grp == "진행테마") & lead]
G["진행테마 상한가마감"] = T[(T.grp == "진행테마") & T.up]
G["단독 상한가"] = T[(T.grp == "단독") & T.up]
G["단독 장대양봉(+10%↑,거래량3배,상한가X)"] = T[(T.grp == "단독") & (T.r >= 0.10) & ~T.up & (T.vr >= 3)]
G["전체 장대양봉(+10%↑,거래량3배,상한가X)"] = T[(T.r >= 0.10) & ~T.up & (T.vr >= 3)]
out = pd.DataFrame([row(k, v) for k, v in G.items()])
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 20)
print(out.to_string(index=False))
