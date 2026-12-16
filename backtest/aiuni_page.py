"""rank.csv → 한 파일 HTML (표+차트). 사용: python aiuni_page.py OUT.html"""
import json, sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from aiuni_desc import DESC
D = Path(__file__).parent / "results_aiuni"
d = pd.read_csv(D / "rank.csv"); meta = json.loads((D / "rank_meta.json").read_text())
px = pd.read_csv(D / "px.csv.gz"); cl = px.pivot(index="date", columns="tk", values="Close").sort_index()
cl = cl.loc["2026-06-01":]
pk = meta["ndx_peak"]
ser = {"dates": list(cl.index)}
for t in list(d.tk) + ["^NDX", "^GSPC", "^SOX"]:
    s = cl[t] / cl.loc[pk, t] * 100
    ser[t] = [None if pd.isna(v) else round(v, 1) for v in s]
g = d.groupby("theme").agg(n=("tk", "size"), rs=("rs", "median"), r=("r_pk", "median"),
                           up=("r_pk", lambda s: int((s > 0).sum())), a60=("above60", "mean")).sort_values("rs", ascending=False).reset_index()
rows = []
for _, x in d.iterrows():
    rows.append(dict(tk=x.tk, th=x.theme, nm=str(x["name"]), ds=DESC.get(x.tk, str(x.industry)), cap=x.cap_b,
                     r=round(x.r_pk * 100, 1), rs=round(x.rs * 100, 1), r20=round(x.r20 * 100, 1), rs20=round(x.rs20 * 100, 1),
                     dd=round(x.dd52 * 100, 1), a20=bool(x.above20), a60=bool(x.above60), sl=round(x.sl60 * 100, 1),
                     lo=round(x.lowpk * 100, 1), dv=x.dv_m, sc=round(x.score)))
data = dict(meta=meta, rows=rows, themes=g.round(4).to_dict("records"), ser=ser)
tpl = (Path(__file__).parent / "aiuni_page.tpl.html").read_text()
Path(sys.argv[1]).write_text(tpl.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":"))))
print("ok", len(rows))
