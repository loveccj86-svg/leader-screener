import numpy as np, pandas as pd
import ipo_cond as Q, ipo_broad as BR
def feats(e):
    X=e["S"]; h,l,c=X["h"],X["l"],X["c"]; pk=e["peak"]; i0=e["i0"]
    f=next((i for i in range(i0,len(c)) if l[i]<=pk*0.45),None)
    if f is None: return None
    mn=np.inf; rb_h=0; rb_c=0
    for i in range(i0-1,f):
        mn=min(mn,l[i]); rb_h=max(rb_h,h[i]/mn-1); rb_c=max(rb_c,c[i]/mn-1)
    return dict(key=e["key"],core=e["core"],d_list_first=f,rb_h=rb_h,rb_c=rb_c,below_ll=bool(min(l[f],pk*0.45)<l[0]),yr=int(X["d"][f][:4]))
EX={"E":dict(tp=[(0.10,1/3),(0.25,1/3)],trail=0.20),"B10":dict(tp=[(0.10,1.0)]),"B10_t10":dict(tp=[(0.10,1.0)],tstop=10),"B10_t20":dict(tp=[(0.10,1.0)],tstop=20),
    "B10_t40":dict(tp=[(0.10,1.0)],tstop=40),"B15_t20":dict(tp=[(0.15,1.0)],tstop=20),"B7_t20":dict(tp=[(0.07,1.0)],tstop=20),"H10_20_t20":dict(tp=[(0.10,0.5),(0.20,0.5)],tstop=20),
    "B10_t20_무손절":dict(tp=[(0.10,1.0)],tstop=20,stop=None),"B10_무손절":dict(tp=[(0.10,1.0)],stop=None),"A_t20":dict(tstop=20),"A_t60":dict(tstop=60)}
rows=[]
for e in BR.EV:
    ft=feats(e)
    if ft is None: continue
    for nm,kw in EX.items():
        r=Q.sim2(e,**kw)
        if r is None or r["out"]=="진행중": continue
        rows.append(dict(ft,ex=nm,out=r["out"],plan=r["plan"],inv=r["inv"],nf=r["nfill"],hold=r["i_exit"]-r["i_first"]))
R=pd.DataFrame(rows); R.to_csv(Q.L.R/"ipo_broad_results.csv",index=False)
print("events with fill", R.key.nunique(), "core", R[R.core].key.nunique())
