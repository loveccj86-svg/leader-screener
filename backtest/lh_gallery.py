"""직전 주도주 반토막 — 차트 모아보기 데이터 (주봉, 한 파일 JSON)."""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

R = Path(__file__).parent / "results_lh"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else R / "gallery.json"
ev = pd.read_csv(R / "events_top30.csv")
L = ev[ev.leader].copy()
px = pd.read_csv(R / "px.csv.gz")
px = px[px.t.isin(set(L.t) | {"NVDA"})]
px["d"] = pd.to_datetime(px.d)
G = {t: g.reset_index(drop=True) for t, g in px.sort_values(["t", "d"]).groupby("t")}
asof = str(px.d.max().date())


def era(pk):
    if pk < "1999-07-01":
        return "1990s"
    if pk <= "2000-12-31":
        return "dot"
    if pk < "2020-01-01":
        return "0319"
    return "20s"


def weekly(g, a, b):
    x = g.iloc[a:b + 1].copy()
    x["o"] = x.c.shift(1).fillna(x.c)  # 시가 대신 전일 종가 (수집 시 시가 미저장)
    w = x.set_index("d").resample("W-FRI").agg({"o": "first", "h": "max", "l": "min", "c": "last", "v": "sum"}).dropna(subset=["c"])
    w["t"] = [str(z.date() - pd.Timedelta(days=4)) for z in w.index]  # 주 시작(월)
    w["o"] = np.minimum(np.maximum(w.o, w.l), w.h)
    return w


def wk(d):
    d = pd.Timestamp(d)
    return str((d - pd.Timedelta(days=d.weekday())).date())


def r4(v):
    return None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), 4)


data = {"asof": asof, "rows": [], "charts": {}}


def add(e, sec, nvda=False):
    g = G[e["t"]]
    ipk, ie, ib = int(e["i_pk"]), int(e["i_e"]), int(e["i_b"])
    irec = None if pd.isna(e.get("i_rec")) else int(e["i_rec"])
    a = max(0, ipk - 252)
    b = min(len(g) - 1, max(ib + 252, ie + 260) if irec is None else max(irec + 20, ib + 60))
    w = weekly(g, a, b)
    pk = float(e["peak"])
    key = f"{e['t']}_{e['peak_d']}"
    mk = [[wk(e["peak_d"]), "PEAK"]]
    if not nvda:
        mk += [[wk(e["e_d"]), "B1"], [wk(e["fr_d"]), "FR"], [wk(e["bot_d"]), "TROUGH"]]
        if irec is not None:
            mk.append([wk(g.d[irec]), "REC"])
    data["charts"][key] = {"t": list(w.t), "o": [round(float(z), 4) for z in w.o], "h": [round(float(z), 4) for z in w.h],
                           "l": [round(float(z), 4) for z in w.l], "c": [round(float(z), 4) for z in w.c],
                           "v": [float(z) for z in w.v], "pk": pk, "mk": mk}
    st = "진행중" if (e["ongoing"] or pd.isna(e.get("r12"))) else ("플러스" if e["r12"] > 0 else "마이너스")
    data["rows"].append({"sym": key, "code": e["t"], "sec": sec, "era": era(str(e["peak_d"])), "peak": str(e["peak_d"]), "hit": str(e.get("e_d", "")),
                         "bot": r4(e.get("bot_pct")), "bdate": str(e.get("bot_d", "")), "fr": r4(e.get("fr_pct")), "frd": str(e.get("fr_d", "")),
                         "dEB": None if nvda else int(e["days_e_b"]), "rs": r4(e["rs"]), "rk": None if int(e["rk"]) < 0 else int(e["rk"]), "spx": r4(e["spx_dd"]),
                         "r6": r4(e.get("r6")), "r12": r4(e.get("r12")), "s12": r4(e.get("s12")), "mdd12": r4(e.get("mdd12")),
                         "rec": None if irec is None else str(g.d[irec].date()), "st": st, "nvda": nvda})


for _, e in L.sort_values("peak_d", ascending=False).iterrows():
    add(e, "live" if e.ongoing else ("idio" if e.kind == "개별" else "mkt"))
# 엔비디아 현재 (아직 종가 -50% 미도달일 수 있음)
g = G["NVDA"]
ipk = int(g.c.idxmax())
last = len(g) - 1
s = px[px.t == "^GSPC"]
add({"t": "NVDA", "peak_d": str(g.d[ipk].date()), "peak": float(g.c[ipk]), "i_pk": ipk, "i_e": last, "i_b": last, "i_rec": np.nan,
     "e_d": "", "bot_pct": g.c[last] / g.c[ipk] - 1, "bot_d": str(g.d[last].date()), "fr_pct": None, "fr_d": "", "rs": 0.1139, "rk": -1,
     "spx_dd": -0.1162, "ongoing": True}, "live", nvda=True)
OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
print("rows", len(data["rows"]), "bytes", OUT.stat().st_size)
