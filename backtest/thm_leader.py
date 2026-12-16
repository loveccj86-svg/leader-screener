"""① 대장주를 미리 고르는 규칙 비교(신호일에 알 수 있던 정보만) ② S·LSCC와 닮은 과거 강세주 찾기 → results_thm/leader.json"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
D = Path(__file__).parent / "results_thm"
END = "2026-12-15"  # 마지막 완성 일봉
px = pd.read_csv(D / "px.csv.gz"); px = px[px.date <= END]  # 수집일 장중 봉 제외
ai = pd.read_csv(Path(__file__).parent / "results_aiuni" / "px.csv.gz"); ai = ai[ai.tk.isin(["LSCC"])]
px = pd.concat([px, ai[ai.date <= END]]); px["date"] = pd.to_datetime(px["date"])
C = px.pivot(index="date", columns="tk", values="Close").sort_index()
V = px.pivot(index="date", columns="tk", values="Volume").sort_index().reindex_like(C)
DV = (C * V).rolling(60, min_periods=20).mean()
E20 = C.ewm(span=20, adjust=False).mean(); E60 = C.ewm(span=60, adjust=False).mean()
H252 = C.rolling(252, min_periods=120).max()
J = json.loads((D / "thm.json").read_text())
NDX = C["^NDX"].dropna(); DATES = NDX.index; LAST = DATES[-1]
ix = lambda d: int(DATES.searchsorted(pd.Timestamp(d)))


def rets(ts, a, b):
    return pd.Series({t: C[t].get(b, np.nan) / C[t].get(a, np.nan) - 1 for t in ts}).dropna()


RULES = ["거래대금 1위", "상대강도 1위", "신고가 먼저", "20EMA 기울기 1위", "최근 3개월 1위", "종합(강도+기울기+고점근접)"]


def picks(ts, a, b):
    a, b = pd.Timestamp(a), pd.Timestamp(b)
    ts = [t for t in ts if DV[t].get(b, 0) == DV[t].get(b, 0) and DV[t].get(b, 0) >= 2e7 and C[t].get(a, np.nan) == C[t].get(a, np.nan)]
    if len(ts) < 3: return {}
    r = rets(ts, a, b)
    out = {"거래대금 1위": max(ts, key=lambda t: DV[t][b]), "상대강도 1위": r.idxmax()}
    first = {}
    for t in ts:
        w = C[t][(C.index > a) & (C.index <= b)]; h = H252[t].shift(1)[w.index]
        hit = w[w > h]
        if len(hit): first[t] = hit.index[0]
    if first: out["신고가 먼저"] = min(first, key=lambda t: (first[t], -r.get(t, 0)))
    i = C.index.get_loc(b)
    sl = {t: E20[t].iloc[i] / E20[t].iloc[i - 10] - 1 for t in ts}
    out["20EMA 기울기 1위"] = max(sl, key=sl.get)
    r63 = rets(ts, C.index[max(0, i - 63)], b); out["최근 3개월 1위"] = r63.idxmax()
    near = pd.Series({t: C[t][b] / H252[t][b] for t in ts})
    sc = r.rank() + pd.Series(sl).rank() + near.rank(); out["종합(강도+기울기+고점근접)"] = sc.idxmax()
    return out


res, keep = [], []
cases = [c for c in J["cases"] if c["kind"] != "현재"]
seen = set()
for c in cases:
    k = (c["th"], c["b"])
    if k in seen: continue
    seen.add(k)
    b = pd.Timestamp(c["b"]); i = ix(b)
    if i + 126 >= len(DATES): continue
    b2 = DATES[i + 126]
    ts = [t for t in J["themes"][c["th"]]["tk"] if t in C.columns]
    pk = picks(ts, c["a"], c["b"])
    if not pk: continue
    f = rets([t for t in ts if C[t].get(b, np.nan) == C[t].get(b, np.nan)], b, b2)
    if len(f) < 3: continue
    med = f.median(); rn = NDX[b2] / NDX[b] - 1; top3 = list(f.sort_values(ascending=False).index[:3]); best = f.idxmax()
    row = dict(case=c["id"], th=c["th"], type=c["type"], b=c["b"], best=best)
    for rname, t in pk.items():
        row[rname] = dict(tk=t, r=float(f.get(t, np.nan)), vs_th=float(f.get(t, np.nan) - med), vs_ndx=float((1 + f.get(t, np.nan)) / (1 + rn) - 1),
                          top3=t in top3, best=t == best)
    res.append(row)
    # 대장 교체: 신호일 상대강도 1위 vs 이후 126일 1위, 옛 대장의 60선 이탈
    ld = pk["상대강도 1위"]; s = C[ld][(C.index > b) & (C.index <= b2)]
    br = s[s < E60[ld][s.index]]
    keep.append(dict(case=c["id"], ld=ld, best=best, same=ld == best, intop3=ld in top3,
                     br60=None if br.empty else str(br.index[0].date()),
                     after_br60=None if br.empty else float(C[ld][b2] / C[ld][br.index[0]] - 1 - (NDX[b2] / NDX[br.index[0]] - 1))))
summ = {}
for rname in RULES:
    xs = [r[rname] for r in res if rname in r and r[rname]["r"] == r[rname]["r"]]
    if not xs: continue
    summ[rname] = dict(n=len(xs), vs_th=float(np.median([x["vs_th"] for x in xs])), beat_th=float(np.mean([x["vs_th"] > 0 for x in xs])),
                       vs_ndx=float(np.median([x["vs_ndx"] for x in xs])), beat_ndx=float(np.mean([x["vs_ndx"] > 0 for x in xs])),
                       top3=float(np.mean([x["top3"] for x in xs])), best=float(np.mean([x["best"] for x in xs])),
                       worst=float(min(x["r"] for x in xs)))
    for ty in ("성장", "방어", "경기·가치"):
        ys = [r[rname] for r in res if rname in r and r["type"] == ty and r[rname]["r"] == r[rname]["r"]]
        if ys: summ[rname][ty] = dict(n=len(ys), vs_th=float(np.median([x["vs_th"] for x in ys])), top3=float(np.mean([x["top3"] for x in ys])))
kp = pd.DataFrame(keep)
chg = dict(n=len(kp), same=float(kp.same.mean()), intop3=float(kp.intop3.mean()), br60=float(kp.br60.notna().mean()),
           after_br60_med=float(kp.after_br60.median()), after_br60_neg=float((kp.after_br60 < 0).mean()))
# 같은 테마 동일 종류 연속 사례에서 대장 유지
# ---------- 닮은꼴 ----------
peak = pd.Timestamp([e for e in J["eps"] if e["ongoing"]][0]["peak"]); N = ix(LAST) - ix(peak)
UNI = sorted({t for v in J["themes"].values() for t in v["tk"] if t in C.columns})


def path(t, p, n):
    i = ix(p)
    if i + n >= len(DATES): return None
    dd = DATES[i:i + n + 1]
    s = C[t].reindex(dd)
    if s.isna().any() or s.iloc[0] <= 0: return None
    pxp = np.log(s.values / s.values[0]); rel = pxp - np.log(NDX[dd].values / NDX[dd].values[0])
    e = E20[t].reindex(dd).values; a20 = float((s.values >= e).mean())
    b20 = int(((s.values[1:] < e[1:]) & (s.values[:-1] >= e[:-1])).sum())
    return pxp, rel, a20, b20


sim = {}
for tgt in ("S", "LSCC"):
    P0 = path(tgt, peak, N)
    cand = []
    for e in J["eps"]:
        if e["ongoing"]: continue
        p = pd.Timestamp(e["peak"])
        for t in UNI:
            q = path(t, p, N)
            if q is None or np.exp(q[1][-1]) - 1 < 0.15: continue
            sc = np.sqrt(np.mean((q[1] - P0[1]) ** 2)) + 0.5 * np.sqrt(np.mean((q[0] - P0[0]) ** 2)) + 0.3 * abs(q[2] - P0[2]) + 0.01 * abs(q[3] - P0[3])
            cand.append((sc, t, e["id"], p, q))
    cand.sort(key=lambda x: x[0])
    out, used = [], set()
    for sc, t, eid, p, q in cand:
        if (t, eid) in used: continue
        used.add((t, eid))
        i = ix(p); j = i + N; dd = DATES[max(0, i - 20): min(len(DATES), j + 253)]
        s = C[t].reindex(dd) / C[t][p] * 100; nd = NDX[dd] / NDX[p] * 100
        def fr(k):
            if j + k >= len(DATES): return None
            d2 = DATES[j + k]; return float((C[t][d2] / C[t][DATES[j]]) / (NDX[d2] / NDX[DATES[j]]) - 1)
        def fa(k):
            if j + k >= len(DATES): return None
            d2 = DATES[j + k]; return float(C[t][d2] / C[t][DATES[j]] - 1)
        w = C[t][DATES[j]:DATES[min(len(DATES) - 1, j + 63)]]
        th = next((k for k, v in J["themes"].items() if t in v["tk"]), "")
        out.append(dict(tk=t, th=th, ep=eid, peak=str(p.date()), score=float(sc), rel_now=float(np.exp(q[1][-1]) - 1), a20=q[2], b20=q[3],
                        f63=fr(63), f126=fr(126), f252=fr(252), a63=fa(63), a126=fa(126), dd63=float(w.min() / w.iloc[0] - 1),
                        ndx_more=bool(NDX[DATES[j]:DATES[min(len(DATES) - 1, j + 63)]].min() < NDX[DATES[j]] * 0.97),
                        x0=-(i - max(0, i - 20)), s=[None if v != v else round(v, 1) for v in s], ndx=[round(v, 1) for v in nd]))
        if len(out) >= 8: break
    i = ix(peak); dd = DATES[max(0, i - 20):]
    sim[tgt] = dict(N=N, rel=float(np.exp(P0[1][-1]) - 1), a20=P0[2], b20=P0[3], x0=-(i - max(0, i - 20)),
                    s=[round(v, 1) for v in C[tgt].reindex(dd) / C[tgt][peak] * 100], ndx=[round(v, 1) for v in NDX[dd] / NDX[peak] * 100], match=out)
# 지금 미국 보안: 규칙별 대장
now = picks([t for t in J["themes"]["사이버보안"]["tk"] if t in C.columns], peak, LAST)
json.dump(dict(rules=RULES, summ=summ, change=chg, rows=res, keep=keep, sim=sim, now_us=now, peak=str(peak.date())),
          open(D / "leader.json", "w"), ensure_ascii=False, default=lambda o: None if o != o else o)
for k, v in summ.items(): print(k, {a: (round(b, 3) if isinstance(b, float) else b) for a, b in v.items() if not isinstance(b, dict)})
print("change", chg); print("now", now)
for k, v in sim.items():
    print(k, round(v["rel"], 3), v["a20"], v["b20"])
    for m in v["match"]: print("  ", m["tk"], m["th"], m["ep"], round(m["score"], 3), round(m["rel_now"], 2), m["f63"], m["f126"], m["dd63"])
