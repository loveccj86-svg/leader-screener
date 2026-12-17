import pandas as pd, numpy as np, json
from ns_groups import group_of
T = pd.read_csv("results_ns/trades.csv", dtype={"code": str}, parse_dates=["date"], low_memory=False)
T = T[T.c1.notna() & T.theme.notna()].copy()
T["g"] = T.theme.map(group_of)
E = pd.read_csv("results_ns/events.csv", parse_dates=["date"]); E["g"] = E.theme.map(group_of)
def cell(v):
    v = v.dropna(); l = v[v <= 0]
    return f"{v.mean()*100:+.1f}% / {(v>0).mean()*100:.0f}%" if len(v) else "–"
NT = T[(T.grp == "새테마") & (T.rk == 1) & T.up]
OT = T[(T.grp == "진행테마") & (T.rk == 1) & T.up]
rows = []
for g, x in NT.groupby("g"):
    o = OT[OT.g == g]
    ev = E[(E.g == g) & E.new]
    top = ev.theme.value_counts().head(3)
    best = x.loc[x.ret5.idxmax()] if x.ret5.notna().any() else None
    worst = x.loc[x.ret5.idxmin()] if x.ret5.notna().any() else None
    rows.append(dict(g=g, n=len(x), g1=x.gap1.mean(), c5=x.ret5.mean(), w5=(x.ret5 > 0).mean(),
                     cell_g1=cell(x.gap1), cell_c1=cell(x.ret1), cell_c3=cell(x.ret3), cell_c5=cell(x.ret5),
                     nu=f"{x.next_up.mean()*100:.0f}%", m5=f"{x.ret5.median()*100:+.1f}%", on=len(o), o5=cell(o.ret5),
                     top=", ".join(f"{t} {c}" for t, c in top.items()),
                     best=f"{best['name']} {best.date:%y.%m.%d} {best.ret5*100:+.0f}%" if best is not None else "",
                     worst=f"{worst['name']} {worst.date:%y.%m.%d} {worst.ret5*100:+.0f}%" if worst is not None else "",
                     y23=cell(x[x.date >= "2023"].gap1) + f" ({(x.date >= '2023').sum()})"))
R = pd.DataFrame(rows).sort_values("c5", ascending=False)
R.to_csv("/home/user/ns/groups.csv", index=False)
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 30); pd.set_option("display.max_colwidth", 60)
print(R[["g", "n", "cell_g1", "cell_c1", "cell_c3", "cell_c5", "nu", "on", "o5", "y23"]].to_string(index=False))
print(R[["g", "top", "best", "worst"]].to_string(index=False))
