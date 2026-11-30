"""봇4 텔레그램 실제 목록(2차 종가확정) 기반 백테스트."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from bot4_streak import COST, OUT, run_trade
from bot4_analyze import d3_only, stat

TPS = [0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.10]
b = pd.read_csv(OUT / "bot4_final.csv", dtype={"code": str})
px = pd.read_csv(OUT / "ohlcv.csv.gz", dtype={"code": str}, parse_dates=["date"]).sort_values(["code", "date"])
px["amt"] = px.volume * (px.high + px.low + px.close) / 3
px["rank"] = px.groupby("date").amt.rank(ascending=False)
G = {c: x.reset_index(drop=True) for c, x in px.groupby("code")}

# 에피소드: 3일째 행. 3일째 기록 없이 4일째부터 나온 건 전날을 3일째로 보정
b = b.sort_values(["code", "sig_date"])
eps = []
seen = set()
for _, r in b.iterrows():
    key = (r.code, r.base_date)
    x = G[r.code]
    i = int(np.where(x.date == pd.Timestamp(r.sig_date))[0][0])
    d3 = i - (r.nth - 3)
    if (r.code, d3) in seen:
        continue
    seen.add((r.code, d3))
    if r.nth != 3 and any((r.code, d3 + k) in seen for k in []):
        pass
    eps.append(dict(r) | {"d3": d3, "first_seen_nth": int(r.nth)})
ep = pd.DataFrame(eps)
ep = ep[ep.first_seen_nth <= 4]  # 5일째부터 처음 잡힌 건 제외
ep = ep[[G[c].date[d] >= pd.Timestamp("2026-10-02") for c, d in zip(ep.code, ep.d3)]]

rows = []
for j, e in ep.iterrows():
    x = G[e.code]
    o, h, l, c, v, a, rk = (x[k].to_numpy(float) for k in ["open", "high", "low", "close", "volume", "amt", "rank"])
    d3 = int(e.d3)
    ma20 = pd.Series(c).rolling(20, min_periods=15).mean().to_numpy()
    bi = np.where(x.date == pd.Timestamp(e.base_date))[0]
    bi = int(bi[0]) if len(bi) else None
    feat = dict(
        d3_date=str(x.date[d3].date()), above=bool(c[d3] > ma20[d3]) if not np.isnan(ma20[d3]) else None,
        ma20_gap=c[d3] / ma20[d3] - 1 if not np.isnan(ma20[d3]) else np.nan,
        d3_rank=rk[d3], d3_body=c[d3] / o[d3] - 1,
        d3_pos=(c[d3] - l[d3]) / (h[d3] - l[d3]) if h[d3] > l[d3] else np.nan,
        drop3=c[d3] / c[d3 - 3] - 1,
        vol_vs_base=v[d3] / v[bi] if bi is not None else np.nan,
        drop_base=c[d3] / c[bi] - 1 if bi is not None else np.nan,
        d4_high=h[d3 + 1] / c[d3] - 1 if d3 + 1 < len(c) else np.nan,
        d4_gap=o[d3 + 1] / c[d3] - 1 if d3 + 1 < len(c) else np.nan,
    )
    ep.loc[j, list(feat)] = pd.Series(feat)
    s = d3 - 2
    above = feat["above"] if feat["above"] is not None else True
    for tp in TPS:
        for name, r in [("RULE", run_trade(h, c, s, above, tp)), ("A_all", run_trade(h, c, s, True, tp)),
                        ("B_all", run_trade(h, c, s, False, tp)), ("D3_only", d3_only(h, c, d3, tp))]:
            if r is None or r.get("status") == "open":
                continue
            rows.append({"j": j, "variant": name, "tp": tp, "buys": r["buys"], "ret": r["exit"] / r["avg"] - 1 - COST,
                         "tp_hit": r["exit"] >= r["avg"] * (1 + tp) - 1e-9})
ep.to_csv(OUT / "actual_episodes.csv", encoding="utf-8-sig")
res = pd.DataFrame(rows).merge(ep, left_on="j", right_index=True)
res.to_csv(OUT / "actual_variants.csv", index=False, encoding="utf-8-sig")
print("episodes", len(ep), "first_seen", ep.first_seen_nth.value_counts().to_dict())
print(res.groupby(["variant", "tp"]).apply(stat, include_groups=False).round(3).to_string())
