"""bot4_streak.py 결과(캐시 일봉 + events.csv)로 변형 규칙·필터 비교."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from bot4_streak import COST, OUT, run_trade  # noqa: E402

TPS = [0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.10, 0.15]


def d3_only(h, c, d3, tp):
    k = d3 + 1
    if k >= len(c):
        return None
    tgt = c[d3] * (1 + tp)
    return {"exit": tgt if h[k] >= tgt else c[k], "avg": c[d3], "buys": 1}


def load():
    px = pd.read_csv(OUT / "ohlcv.csv.gz", dtype={"code": str}, parse_dates=["date"]).sort_values(["code", "date"])
    ev = pd.read_csv(OUT / "events.csv", dtype={"code": str})
    return px, ev


def variants(px, ev):
    g = {c: x.reset_index(drop=True) for c, x in px.groupby("code")}
    rows = []
    for i, e in ev.iterrows():
        x = g[e.code]
        h, c = x.high.to_numpy(float), x.close.to_numpy(float)
        d3 = int(np.where(x.date == pd.Timestamp(e.d3_date))[0][0])
        s = d3 - 2
        for tp in TPS:
            res = {
                "RULE": run_trade(h, c, s, bool(e.above_ma20), tp),
                "A_all": run_trade(h, c, s, True, tp),
                "B_all": run_trade(h, c, s, False, tp),
                "D3_only": d3_only(h, c, d3, tp),
            }
            for v, r in res.items():
                if r is None or r.get("status") == "open":
                    continue
                rows.append({"i": i, "variant": v, "tp": tp, "buys": r["buys"],
                             "ret": r["exit"] / r["avg"] - 1 - COST,
                             "tp_hit": r.get("status") == "tp" or (v == "D3_only" and r["exit"] > c[d3] * (1 + tp) - 1e-9)})
    return pd.DataFrame(rows)


def stat(d):
    if d.empty:
        return pd.Series({"n": 0})
    pnl = d.ret * d.buys
    gain, loss = pnl[pnl > 0].sum(), -pnl[pnl < 0].sum()
    return pd.Series({"n": len(d), "win": (d.ret > 0).mean(), "tp_hit": d.tp_hit.mean(), "avg_ret": d.ret.mean(),
                      "sum_pnl_units": pnl.sum(), "pf": gain / loss if loss else np.inf,
                      "worst": d.ret.min(), "avg_buys": d.buys.mean()})


if __name__ == "__main__":
    px, ev = load()
    r = variants(px, ev)
    r = r.merge(ev, left_on="i", right_index=True)
    r.to_csv(OUT / "variants.csv", index=False, encoding="utf-8-sig")
    print(r.groupby(["variant", "tp"]).apply(stat, include_groups=False).round(3).to_string())
