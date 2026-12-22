"""넓은 표본(국내 신규상장 −50% 714건)에서 청산 규칙 격자 + 앞(2015~20)/뒤(2021~26) 나눠 검증."""
import itertools, numpy as np, pandas as pd
import ipo_cond as Q, ipo_broad as BR
from ipo_broad_run import feats
TP=[0.05,0.07,0.10,0.15,0.20]; TS=[None,10,20,40,60]; ST=[("없음",dict(stop=None)),("고점-70%",dict(stop=0.30)),("고점-75%",dict(stop=0.25)),("평단-15%",dict(stop=None,astop=0.15)),("평단-20%",dict(stop=None,astop=0.20)),("평단-30%",dict(stop=None,astop=0.30))]
FT={}
for e in BR.EV:
    f=feats(e)
    if f: FT[e["key"]]=f
rows=[]
for e in BR.EV:
    if e["key"] not in FT: continue
    f=FT[e["key"]]
    for tp,ts,(sn,sk) in itertools.product(TP,TS,ST):
        r=Q.sim2(e,tp=[(tp,1.0)],tstop=ts,**sk)
        if r is None or r["out"]=="진행중": continue
        rows.append((e["key"],f["core"],f["yr"],f["rb_c"],tp,ts or 0,sn,r["plan"],r["inv"],r["i_exit"]-r["i_first"]))
G=pd.DataFrame(rows,columns=["key","core","yr","rb_c","tp","ts","st","plan","inv","hold"])
G.to_parquet(Q.L.R/"ipo_exit_grid.parquet")
print(len(G))
