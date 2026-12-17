"""새 테마 첫날 대장 상한가 사례 차트 데이터 -> /home/user/ns/gal.json"""
import json, sys
import numpy as np, pandas as pd
from ns_groups import group_of
BT = __import__("pathlib").Path(__file__).parent
R = BT / "results_ns"
T = pd.read_csv(R / "trades.csv", dtype={"code": str}, parse_dates=["date"], low_memory=False)
th = pd.read_csv(R / "themes.csv", dtype={"code": str})
A = T[(T.grp == "새테마") & (T.rk == 1) & T.up & (T.date < "2026-12-17")].copy()
px = pd.read_parquet(sys.argv[1], columns=["code", "date", "o", "h", "l", "c", "v"])
px = px[px.code.isin(set(A.code))]
G = {c: x.reset_index(drop=True) for c, x in px.groupby("code")}
# 같은 날 같은 테마에서 +10% 이상 오른 종목
co = T[(T.r >= 0.10) & T.theme.notna()].groupby(["theme", "date"]).apply(
    lambda x: [[n, round(float(r) * 100, 1)] for n, r in sorted(zip(x["name"].fillna(""), x.r), key=lambda z: -z[1])][:8], include_groups=False).to_dict()
cards = []
A["yr"] = A.date.dt.year
rep = A[A.yr < 2020].sort_values("ret5")
rep = pd.concat([rep.groupby("yr").head(5), rep.groupby("yr").tail(5)]).drop_duplicates()
A["rep"] = A.index.isin(rep.index)
# 2010~ 전부 싣기 (연도×테마군 표에서 바로 보기)
for _, e in A.sort_values("date").iterrows():
    x = G[e.code]
    i = int(np.searchsorted(x.date.values, np.datetime64(e.date)))
    a, b = max(0, i - 45), min(len(x), i + 16)
    s = x.iloc[a:b]
    full = x.c.iloc[:b]
    e20 = full.ewm(span=20, adjust=False).mean().iloc[a:b]
    e60 = full.ewm(span=60, adjust=False).mean().iloc[a:b]
    rd = (lambda z: int(round(z))) if e.c >= 100 else (lambda z: round(float(z), 2))
    nz = lambda v: None if pd.isna(v) else round(float(v), 4)
    cards.append({
        "k": f"{e.code}_{e.date:%Y%m%d}", "code": e.code, "name": e["name"], "date": f"{e.date:%Y-%m-%d}", "theme": e.theme, "g": group_of(e.theme),
        "ns": int(e.ns), "tn": int(e.tn), "r": nz(e.r), "amt": round(float(e.amt) / 1e8), "ir": nz(e.ir), "ab": str(e.ab60) == "True",
        "dd52": nz(e.dd52), "r20": nz(e.r20p), "quiet": str(e.quiet) == "True",
        "g1": nz(e.gap1), "h1": nz(e.hi1), "c1": nz(e.ret1), "c3": nz(e.ret3), "c5": nz(e.ret5), "nu": bool(e.next_up) if pd.notna(e.c1) else None,
        "co": co.get((e.theme, e.date), []),
        "d": [int(f"{t:%y%m%d}") for t in s.date], "o": [rd(v) for v in s.o], "h": [rd(v) for v in s.h], "l": [rd(v) for v in s.l],
        "c": [rd(v) for v in s.c], "v": [int(v) for v in s.v], "e20": [rd(v) for v in e20], "e60": [rd(v) for v in e60]})
json.dump(cards, open("/home/user/ns/gal.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(len(cards))
