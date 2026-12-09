"""역사적 신고가 후 -50% 반토막 반등 — 차트 모아보기 데이터 (연도별 파일).

카드 1장 = 이벤트 1건. 차수 B1/B2/B3 = 고점 대비 -50/-60/-70% 첫 터치(그 가격 체결 가정).
차수마다 +20% 익절 / -15% 종가 손절 / 60일 종가 (각 차수 독립 청산, 1:1:1).
추천 규칙: 런업 10배 미만(C) + 지수 52주 고점 대비 -10% 이하(D) 이벤트에서,
           매수가가 전일 EMA60 -20% 이하(A) 그리고 기준선120 -20% 이하(B)인 차수만 체결.
"""
import collections
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from b4_alt import ema  # noqa: E402
from ath_half import trade  # noqa: E402

R = Path(__file__).parent / "results_b4"
OUT = Path("/home/claude/halfpage")
LV = (0.50, 0.60, 0.70)


def main():
    E = pd.read_csv(R / "ath_half_events.csv", dtype={"code": str})
    E = E[(E.amt_dur > 0) & (~E.bad)]
    px = pd.concat([pd.read_parquet(R / f"pxL_{j}.parquet") for j in range(10)])
    px = px[px.code.isin(set(E.code))].sort_values(["code", "date"])
    G = {c: x.reset_index(drop=True) for c, x in px.groupby("code")}
    Y = collections.defaultdict(lambda: {"sections": {"pass": [], "fail": []}, "charts": {}})
    for _, e in E.iterrows():
        x = G[e.code]
        d = x.date.dt.strftime("%Y-%m-%d").to_numpy()
        o, h, l, c = (x[k].to_numpy(float) for k in "ohlc")
        n = len(c)
        idx = {v: i for i, v in enumerate(d)}
        s, pi, t = idx[e.ath_date], idx[e.peak_date], idx[e.hit_date]
        pk = h[pi]
        kj = (pd.Series(h).rolling(120, 120).max() + pd.Series(l).rolling(120, 120).min()).to_numpy() / 2
        e60 = ema(c, 60)
        evc = bool(e.runup < 10) and bool(e.ix_dd <= -0.1)
        mk = [[d[s], "ATH", round(float(h[s]))], [d[pi], "PEAK", round(float(pk))]]
        tr = []
        last = t
        for k, L in enumerate(LV):
            lv = pk * (1 - L)
            for j in range(t, min(n, t + 250)):
                if h[j] > pk:
                    break
                if l[j] <= lv:
                    ent = min(o[j], lv)
                    r = trade(o, h, l, c, j, ent)
                    if not r:
                        break
                    ok = bool(ent <= e60[j - 1] * 0.8 and ent <= kj[j - 1] * 0.8)
                    ex = j + r[1]
                    tr.append(dict(k=k + 1, ret=r[0], last=r[2], ok=ok))
                    mk.append([d[j], f"B{k + 1}" + ("" if ok else "x"), round(float(ent))])
                    mk.append([d[min(ex, n - 1)], {"TP": "TP", "SL": "SL", "TIME": "TIME", "OPEN": "OPEN"}[r[2]] + str(k + 1),
                               round(float(c[min(ex, n - 1)] if r[2] != "TP" else ent * 1.2))])
                    last = max(last, ex)
                    break
        use = [z for z in tr if z["ok"]] if evc else []
        allr = [z["ret"] for z in tr]
        rec = float(np.mean([z["ret"] for z in use])) if use else None
        op = any(z["last"] == "OPEN" for z in (use if evc else tr))
        if evc and not use:
            st = "조건 미충족"
        elif op:
            st = "진행중"
        elif evc:
            st = "익절" if rec > 0 else "손절"
        else:
            st = "익절" if np.mean(allr) > 0 else "손절"
        lo = max(0, s - 30, t - 260)
        hi = min(n, last + 25)
        key = f"{e.code}_{e.hit_date}"
        yr = e.hit_date[:4]
        Y[yr]["charts"][key] = {"t": list(d[lo:hi]), "o": [round(float(z)) for z in o[lo:hi]], "h": [round(float(z)) for z in h[lo:hi]],
                                "l": [round(float(z)) for z in l[lo:hi]], "c": [round(float(z)) for z in c[lo:hi]],
                                "v": [int(z) for z in x.v.to_numpy()[lo:hi]], "mk": mk, "pk": round(float(pk))}
        Y[yr]["sections"]["pass" if evc else "fail"].append({
            "sym": key, "code": e.code, "name": e["name"], "ix": e.mkt, "ath": e.ath_date, "peak": e.peak_date, "hit": e.hit_date,
            "amt": round(float(e.amt_dur)), "ratio": round(float(e.amt_ratio), 1) if np.isfinite(e.amt_ratio) else None,
            "runup": round(float(e.runup), 1), "ixdd": round(float(e.ix_dd), 3), "trough": round(float(e.trough_dd), 3),
            "st": st, "ret": None if rec is None and evc else round(rec if evc else float(np.mean(allr)), 4) if allr else None,
            "nb": len(use) if evc else len(tr), "nall": len(tr), "rets": [[z["k"], round(z["ret"], 4), z["last"], z["ok"]] for z in tr]})
    OUT.mkdir(exist_ok=True)
    idx = {}
    asof = str(px.date.max().date())
    for yr, dd in sorted(Y.items()):
        for k in dd["sections"]:
            dd["sections"][k].sort(key=lambda r: r["hit"], reverse=True)
        st = {}
        for k, a in dd["sections"].items():
            r_ = np.array([z["ret"] for z in a if z["ret"] is not None and z["st"] not in ("진행중", "조건 미충족")])
            st[k] = {"n": len(a), "c": int(len(r_)), "win": round(float((r_ > 0).mean()), 3) if len(r_) else None,
                     "avg": round(float(r_.mean()), 4) if len(r_) else None,
                     "pf": round(float(r_[r_ > 0].sum() / -r_[r_ <= 0].sum()), 2) if len(r_) and r_[r_ <= 0].sum() < 0 else None}
        idx[yr] = st
        dd["asof"] = asof
        (OUT / f"charts_{yr}.json").write_text(json.dumps(dd, ensure_ascii=False, separators=(",", ":")))
    (OUT / "years.json").write_text(json.dumps(idx, ensure_ascii=False))
    print({y: sum(v["n"] for v in s.values()) for y, s in idx.items()})
    print(json.dumps(idx, ensure_ascii=False)[:600])


if __name__ == "__main__":
    main()
