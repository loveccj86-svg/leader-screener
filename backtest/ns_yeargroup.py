import pandas as pd, numpy as np, json
from ns_groups import group_of
T = pd.read_csv("results_ns/trades.csv", dtype={"code": str}, parse_dates=["date"], low_memory=False)
NT = T[(T.grp == "새테마") & (T.rk == 1) & T.up & T.c1.notna()].copy()
NT["g"] = NT.theme.map(group_of); NT["y"] = NT.date.dt.year
cells = {}
for (y, g), x in NT.groupby(["y", "g"]):
    tops = x.theme.value_counts().head(2)
    cells[f"{y}|{g}"] = {"n": len(x), "g1": round(float(x.gap1.mean()), 4), "c5": round(float(x.ret5.mean()), 4) if x.ret5.notna().any() else None,
                         "m5": round(float(x.ret5.median()), 4) if x.ret5.notna().any() else None,
                         "top": ", ".join(f"{t} {c}" for t, c in tops.items()),
                         "lead": ", ".join(x.sort_values("ret5", ascending=False)["name"].head(3).tolist())}
tcells = {}
for (y, t), x in NT.sort_values("date").groupby(["y", "theme"]):
    tcells[f"{y}|{t}"] = {"n": len(x), "g1": round(float(x.gap1.mean()), 4), "c5": round(float(x.ret5.mean()), 4) if x.ret5.notna().any() else None,
                          "m5": round(float(x.ret5.median()), 4) if x.ret5.notna().any() else None,
                          "ev": [f"{d:%m.%d} {n} {g*100:+.0f}%/{'–' if pd.isna(c) else f'{c*100:+.0f}%'}" for d, n, g, c in zip(x.date, x["name"], x.gap1, x.ret5)]}
tg = NT.groupby("theme").g.first().to_dict()
tn = NT.theme.value_counts().to_dict()
yrs = sorted(NT.y.unique()); gs = NT.g.value_counts().index.tolist()
json.dump({"years": [int(y) for y in yrs], "groups": gs, "cells": cells, "tcells": tcells, "tg": tg, "tn": tn}, open("/home/user/ns/yg.json", "w"), ensure_ascii=False)
# md: 연도별 건수 상위 3군
lines = ["| 연도 | 건수 | 가장 많이 터진 테마군 (건수 · 다음날 시가 · 5일) | 대표 테마 |", "|---|---|---|---|"]
for y in yrs:
    x = NT[NT.y == y]; vc = x.g.value_counts().head(3)
    seg = []; th = []
    for g, n in vc.items():
        c = cells[f"{y}|{g}"]; seg.append(f"{g} {n} · {c['g1']*100:+.1f}% · {c['c5']*100:+.1f}%" if c['c5'] is not None else f"{g} {n} · {c['g1']*100:+.1f}%")
        th.append(c["top"].split(",")[0])
    lines.append(f"| {y} | {len(x)} | " + "<br>".join(seg) + " | " + " / ".join(th) + " |")
open("/home/user/ns/yg.md", "w").write("\n".join(lines))
# 연도별 세부 테마 (건수 많은 순 상위 8)
L = []
for y in yrs:
    x = NT[NT.y == y]
    L.append(f"\n**{y}년** ({len(x)}건)\n\n| 세부 테마 (테마군) | 건수 | 날짜 · 대장 · 다음날 시가 / 5일 |\n|---|---|---|")
    for t, n in x.theme.value_counts().head(8).items():
        L.append(f"| {t} ({tg[t]}) | {n} | " + " · ".join(tcells[f'{y}|{t}']['ev'][:4]) + (" …" if n > 4 else "") + " |")
open("/home/user/ns/yt.md", "w").write("\n".join(L))
print("\n".join(lines))
