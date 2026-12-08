"""봇4 백테스트 결과 → 차트 모아보기 페이지용 data.json."""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from b4_engine import simulate, stats  # noqa: E402
from b4_run import load_A, load_B, arrays, ema  # noqa: E402

O = Path(__file__).parent / "results_b4"
epA = pd.read_csv(O / "ep_A.csv", index_col=0, dtype={"code": str})
epB = pd.read_csv(O / "ep_B.csv", index_col=0, dtype={"code": str})
gA = pd.read_csv(O / "grid_A.csv.gz", dtype={"en": str})
gB = pd.read_csv(O / "grid_B.csv.gz", dtype={"en": str})
pxA, _ = load_A()
pxB, nB = load_B()
lj = json.loads((Path(__file__).parent / "results_leaders/past_leaders.json").read_text())["leaders"]
for x in lj:
    nB.setdefault(x["tk"][:6], x.get("name") or x.get("nm"))
epB["name"] = epB.code.map(nB).fillna(epB.code)
GA = arrays(pxA[pxA.code.isin(epA.code)])
GB = arrays(pxB[pxB.code.isin(epB.code)])

# 실제 봇4 목록 매핑
b = pd.read_csv(Path(__file__).parent / "results_bot4/bot4_final.csv", dtype={"code": str})
act = set()
for _, r in b.iterrows():
    if r.code in GA:
        d = list(GA[r.code]["date"])
        if r.sig_date in d:
            act.add((r.code, d.index(r.sig_date) - (r.nth - 1)))
epA["actual"] = [(c, s) in act for c, s in zip(epA.code, epA.s)]


def st(r):
    s = stats(r)
    return {k: (None if (isinstance(v, float) and not np.isfinite(v)) else round(float(v), 4)) for k, v in s.items()}


def grp(g, ep, en, sl, key):
    x = g[(g.en == en) & (g.sl == sl)]
    k = key(ep.loc[x.ep]).values
    out = []
    for v in pd.unique(k):
        if v is None or (isinstance(v, float) and np.isnan(v)):
            continue
        out.append({"g": str(v)} | st(x.ret[k == v]))
    return out


T = {}
# 손절 % sweep
for nm, g, ep, m in [("A_all", gA, epA, None), ("A_act", gA, epA, epA.actual), ("B_all", gB, epB, None)]:
    x = g[g.en == "345"]
    if m is not None:
        x = x[x.ep.isin(ep.index[m])]
    T["sl_" + nm] = [{"g": f"-{int(sl*100)}%" if sl else "없음"} | st(y.ret) |
                     {"stop": round(float((y["last"] == "STOP").mean()), 3)} for sl, y in x.groupby("sl")]
# 최대 반등 (멈춘날 이후, 평단 대비)
for nm, g in [("A", gA), ("B", gB)]:
    y = g[(g.en == "345") & (g.sl == 0)]
    T["mfe_" + nm] = {f"p{int(q*100)}": round(float(y.mfe.quantile(q)), 4) for q in [.1, .25, .5, .75, .9]} | {
        "neg": round(float((y.mfe <= 0).mean()), 3)}
# 차수 비교
for nm, g in [("A", gA), ("B", gB)]:
    T["en_" + nm] = [{"g": en} | st(y.ret) for en, y in g[g.sl == 0].groupby("en")]


def amt_bin(e):
    return pd.cut(e.base_amt, [0, 300, 500, 1000, 2000, 1e9], labels=["~300억", "300~500억", "500~1000억", "1000~2000억", "2000억~"], right=False).astype(str)


def rel_bin(e):
    return pd.cut(e.base_rel, [0, 5, 10, 20, 40, 1e9], labels=["평소의 5배 미만", "5~10배", "10~20배", "20~40배", "40배 이상"], right=False).astype(str)


def nh(e):
    return pd.Series(np.where(e.nath.astype(str) == "True", "역사적 신고가", np.where(e.nh52.astype(str) == "True", "52주 신고가(역사적 아님)", "신고가 아님")), index=e.index)


def ab3(e):
    return e.above3.map({True: "EMA20 위", False: "EMA20 아래"})


def ab4(e):
    return e.above4.map({True: "EMA20 위", False: "EMA20 아래"})


def ovk(e):
    return e.ov_any.map({True: "기준선120 겹침", False: "겹침 없음"})


def rec_mask(e):
    kjok = e.ov_any.astype(str) != "True"
    deep = (e.gap20_3 <= -0.08) | (e.base_to_d3 <= -0.2)
    return kjok & deep


T["q1_A"] = grp(gA, epA, "345", 0, amt_bin)
T["q1_B"] = grp(gB, epB, "345", 0, lambda e: pd.cut(e.base_amt, [0, 100, 300, 500, 1000, 1e9], labels=["~100억", "100~300억", "300~500억", "500~1000억", "1000억~"], right=False).astype(str))
T["q1r_A"] = grp(gA, epA, "345", 0, rel_bin)
T["q1r_B"] = grp(gB, epB, "345", 0, rel_bin)
T["q2_B"] = grp(gB, epB, "345", 0, nh)
T["q3_A"] = grp(gA, epA, "3", 0, ab3)
T["q3_B"] = grp(gB, epB, "3", 0, ab3)
T["q4_A"] = grp(gA, epA, "4", 0, ab4)
T["q4_B"] = grp(gB, epB, "4", 0, ab4)
T["q5_B"] = grp(gB, epB, "345", 0, ovk)
T["q5_3up_B"] = grp(gB, epB.assign(k=epB.above3.astype(str) + epB.ov3.astype(str)), "3", 0, lambda e: e.k.map({"TrueTrue": "EMA20 위 + 겹침", "TrueFalse": "EMA20 위 + 겹침 없음"}))
T["q5_4dn_B"] = grp(gB, epB.assign(k=epB.above4.astype(str) + epB.ov4.astype(str)), "4", 0, lambda e: e.k.map({"FalseTrue": "EMA20 아래 + 겹침", "FalseFalse": "EMA20 아래 + 겹침 없음"}))


# 추천 로직: 겹침 제외 + 깊은 눌림, -15% 종가 손절
def recrun(ep, G, m):
    r = []
    for _, x in ep[m].iterrows():
        a = G[x.code]
        z = simulate(a["o"], a["h"], a["l"], a["c"], int(x.s), entries=(3, 4, 5), sl=0.15, sl_close=True)
        if z:
            r.append((x.d3_date, z["ret"]))
    return r


rec = {}
for nm, ep, G, sp in [("A", epA, GA, "2026-10-01"), ("B", epB, GB, "2021-01-01")]:
    r = recrun(ep, G, rec_mask(ep))
    allr = recrun(ep, G, pd.Series(True, index=ep.index))
    rec[nm] = {"rec": st([v for _, v in r]), "rec_early": st([v for d, v in r if d < sp]),
               "rec_late": st([v for d, v in r if d >= sp]), "all": st([v for _, v in allr])}
T["rec"] = rec

# ---------- 차트 ----------
def chart(ep_row, G, en, sl, sl_close=False, src="A"):
    a = G[ep_row.code]
    z = simulate(a["o"], a["h"], a["l"], a["c"], int(ep_row.s), entries=en, sl=sl, sl_close=sl_close)
    if z is None:
        return None
    b0 = int(ep_row.base_i)
    lo = max(0, b0 - 15)
    hi = min(len(a["c"]), z["exit_i"] + 8)
    c = a["c"]
    e20 = ema(c, 20)
    hh = pd.Series(a["h"]).rolling(120, min_periods=120).max().to_numpy()
    ll = pd.Series(a["l"]).rolling(120, min_periods=120).min().to_numpy()
    kj = (hh + ll) / 2
    r2 = lambda v: None if not np.isfinite(v) else float(f"{v:.6g}")
    return {
        "c": ep_row.code, "n": str(ep_row.get("name") or ep_row.code), "src": src,
        "d": list(a["date"][lo:hi]),
        "k": [[r2(a[q][i]) for q in "ohlc"] for i in range(lo, hi)],
        "e": [r2(v) for v in e20[lo:hi]], "j": [r2(v) for v in kj[lo:hi]],
        "b": b0 - lo, "ev": [[i - lo, kd, r2(p)] for i, kd, p in z["events"]],
        "hl": (z["halt"] - lo) if z["halt"] is not None else None,
        "ret": round(z["ret"], 4), "mfe": None if not np.isfinite(z["mfe_after_halt"]) else round(z["mfe_after_halt"], 4),
        "avg": r2(z["avg"]), "amt": round(float(ep_row.base_amt)), "st": int(ep_row.streak),
        "d3": ep_row.d3_date, "gap20": round(float(ep_row.gap20_3), 3),
    }


def pick(ep, n, recent_first=True):
    return ep.sort_values("d3_date", ascending=not recent_first).head(n)


C = {}
C["act"] = [chart(r, GA, (3, 4, 5), None) for _, r in pick(epA[epA.actual], 200).iterrows()]
amtA = amt_bin(epA)
C["amt"] = []
for k in ["~300억", "300~500억", "500~1000억", "1000~2000억", "2000억~"]:
    C["amt"] += [chart(r, GA, (3, 4, 5), None) | {"grp": k} for _, r in pick(epA[amtA == k], 36).iterrows()]
nhB = nh(epB)
C["nh"] = []
for k in ["역사적 신고가", "52주 신고가(역사적 아님)", "신고가 아님"]:
    C["nh"] += [chart(r, GB, (3, 4, 5), None, src="B") | {"grp": k} for _, r in pick(epB[nhB == k], 40).iterrows()]
C["up3"] = []
for k, m in [("EMA20 위", epA.above3 == True), ("EMA20 아래", epA.above3 == False)]:  # noqa: E712
    C["up3"] += [chart(r, GA, (3,), None) | {"grp": k} for _, r in pick(epA[m], 40).iterrows()]
C["dn4"] = []
for k, m in [("EMA20 아래", epA.above4 == False), ("EMA20 위", epA.above4 == True)]:  # noqa: E712
    C["dn4"] += [chart(r, GA, (4,), None) | {"grp": k} for _, r in pick(epA[m], 40).iterrows()]
C["kj"] = []
for k, m in [("기준선120 겹침", epB.ov_any.astype(str) == "True"), ("겹침 없음", epB.ov_any.astype(str) == "False")]:
    C["kj"] += [chart(r, GB, (3, 4, 5), None, src="B") | {"grp": k} for _, r in pick(epB[m], 40).iterrows()]
C["rec"] = [chart(r, GA, (3, 4, 5), 0.15, True) | {"grp": "2026 전종목"} for _, r in pick(epA[rec_mask(epA)], 40).iterrows()]
C["rec"] += [chart(r, GB, (3, 4, 5), 0.15, True, src="B") | {"grp": "장기 주도주"} for _, r in pick(epB[rec_mask(epB)], 40).iterrows()]
C = {k: [x for x in v if x] for k, v in C.items()}
meta = {"nA": len(epA), "nB": len(epB), "nAct": int(epA.actual.sum()),
        "A_range": [epA.d3_date.min(), epA.d3_date.max()], "B_range": [epB.d3_date.min(), epB.d3_date.max()],
        "B_codes": int(epB.code.nunique()), "A_codes": int(epA.code.nunique())}
out = Path("/home/claude/b4page")
out.mkdir(exist_ok=True)
(out / "data.json").write_text(json.dumps({"meta": meta, "T": T, "C": C}, ensure_ascii=False, separators=(",", ":")))
print(meta, {k: len(v) for k, v in C.items()}, (out / "data.json").stat().st_size)
print(json.dumps(T["rec"], ensure_ascii=False))
