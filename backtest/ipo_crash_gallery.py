"""신규 상장 연속 급등 → -50~-60% 반등 — 차트 모아보기 데이터 (상장 연도별 파일).

카드 1장 = 종목 1개. 표시: 상장일, 고점, -50/-55/-60% 첫 터치(B1/B2/B3), 각 차수 20일 안 최고가(MX1~3), 실제 바닥.
카드 결과값 = -55% 진입 20일 최대 반등 (-55% 미도달이면 -50%).
"""
import collections
import json
from pathlib import Path
import numpy as np
import pandas as pd

BT = Path(__file__).parent
import sys
MKT = sys.argv[1] if len(sys.argv) > 1 else "KR"
OUT = Path("/home/claude/usipopage" if MKT == "US" else "/home/claude/ipopage")
RES = BT / ("results_us_ipo" if MKT == "US" else "results_ipo")
CHK = {"선바이오", "에스와이", "지노믹트리", "상신전자", "씨티알모빌리티", "타임X AI", "비트맥스", "아리바이오홀딩스"}
LV = (("-50", 0.5), ("-55", 0.45), ("-60", 0.4))


def main():
    E = pd.read_csv(RES / "ipo_crash_events.csv", dtype={"code": str})
    E = E[(E.surge >= 0.3) & E.hit]
    if MKT == "US":
        px = pd.read_parquet(RES / "px.parquet")
    else:
        px = pd.concat([pd.read_parquet(BT / f"results_b4/pxL_{j}.parquet", columns=["code", "date", "o", "h", "l", "c", "v"]) for j in range(10)])
    px = px[px.code.isin(set(E.code))].sort_values(["code", "date"])
    G = {c: x[(x.o > 0) & (x.v > 0)].reset_index(drop=True) for c, x in px.groupby("code")}
    Y = collections.defaultdict(lambda: {"sections": {"pass": [], "fail": []}, "charts": {}})
    for _, e in E.iterrows():
        x = G[e.code]
        d = x.date.dt.strftime("%Y-%m-%d").to_numpy()
        h, l = x.h.to_numpy(float), x.l.to_numpy(float)
        n = len(d)
        idx = {v: i for i, v in enumerate(d)}
        pk = float(e.peak)
        mk = [[d[0], "LIST"], [e.peak_date, "PEAK"]]
        last = idx[e.trough_date]
        rets = []
        for k, (lab, f) in enumerate(LV):
            t = e[f"t{lab}"]
            if not isinstance(t, str):
                continue
            j = idx[t]
            mk.append([t, f"B{k + 1}"])
            e2 = min(n, j + 21)
            if j + 1 < n:
                m = j + 1 + int(np.argmax(h[j + 1:e2]))
                mk.append([d[m], f"MX{k + 1}"])
                last = max(last, m)
            rets.append([lab, None if pd.isna(e[f"mx{lab}_20"]) else round(float(e[f"mx{lab}_20"]), 4),
                         None if pd.isna(e[f"mx{lab}_60"]) else round(float(e[f"mx{lab}_60"]), 4)])
        mk.append([e.trough_date, "TROUGH"])
        main_r = e["mx-55_20"] if not pd.isna(e["mx-55_20"]) else e["mx-50_20"]
        st = "진행중" if pd.isna(main_r) else ("익절" if main_r >= 0.1 else "손절")
        hi = min(n, last + 30)
        key = f"{e.code}_{e.list_date}"
        yr = e.list_date[:4]
        rnd = (lambda z: round(float(z))) if (pk >= 100 and MKT != "US") else (lambda z: round(float(z), 2 if pk >= 1 else 4))
        Y[yr]["charts"][key] = {"t": list(d[:hi]), "o": [rnd(z) for z in x.o[:hi]], "h": [rnd(z) for z in h[:hi]], "l": [rnd(z) for z in l[:hi]],
                                "c": [rnd(z) for z in x.c[:hi]], "v": [int(z) for z in x.v[:hi]], "mk": mk, "pk": rnd(pk)}
        early = (pd.Timestamp(e.peak_date) - pd.Timestamp(e.list_date)).days <= 30
        Y[yr]["sections"]["pass" if early else "fail"].append({
            "sym": key, "code": e.code, "name": e["name"], "ix": e.market, "list": e.list_date, "run": int(e.run),
            "surge": round(float(e.surge), 3), "peak": e.peak_date, "pkr": round(float(e.peak_vs_open), 3), "hit": e.hit_date,
            "trough": round(float(e.trough_dd), 3), "tdate": e.trough_date, "treb": None if pd.isna(e.trough_reb20) else round(float(e.trough_reb20), 3),
            "chk": e["name"] in CHK or (MKT == "US" and not bool(e.get("is_ipo", True))), "amt20": None if pd.isna(e.get("amt20")) else round(float(e["amt20"])), "ovi": None if pd.isna(e.get("open_vs_ipo")) else round(float(e["open_vs_ipo"]), 3), "st": st, "ret": None if pd.isna(main_r) else round(float(main_r), 4), "rets": rets})
    OUT.mkdir(exist_ok=True)
    asof = str(px.date.max().date())
    idx = {}
    A = Y["ALL"]
    for yr, dd in list(Y.items()):
        if yr == "ALL":
            continue
        A["charts"].update(dd["charts"])
        for k in dd["sections"]:
            A["sections"][k] += dd["sections"][k]
    for yr, dd in sorted(Y.items()):
        st = {}
        for k, a in dd["sections"].items():
            a.sort(key=lambda r: r["list"], reverse=True)
            r_ = np.array([z["ret"] for z in a if z["ret"] is not None])
            st[k] = {"n": len(a), "c": int(len(r_)), "win": round(float((r_ >= 0.1).mean()), 3) if len(r_) else None,
                     "avg": round(float(r_.mean()), 4) if len(r_) else None, "med": round(float(np.median(r_)), 4) if len(r_) else None}
        idx[yr] = st
        dd["asof"] = asof
        (OUT / f"charts_{yr}.json").write_text(json.dumps(dd, ensure_ascii=False, separators=(",", ":")))
    (OUT / "years.json").write_text(json.dumps(idx, ensure_ascii=False))
    print(json.dumps(idx, ensure_ascii=False))


if __name__ == "__main__":
    main()
