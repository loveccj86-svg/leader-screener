import numpy as np, pandas as pd, itertools
import ipo_cond as Q
EX = {
 "E": dict(tp=[(0.10,1/3),(0.25,1/3)], trail=0.20),
 "B10": dict(tp=[(0.10,1.0)]), "B15": dict(tp=[(0.15,1.0)]), "B20": dict(tp=[(0.20,1.0)]),
 "H10_20": dict(tp=[(0.10,0.5),(0.20,0.5)]),
 "H10_T": dict(tp=[(0.10,0.5)], trail=0.15),
 "B10_t20": dict(tp=[(0.10,1.0)], tstop=20), "B10_t40": dict(tp=[(0.10,1.0)], tstop=40), "B10_t60": dict(tp=[(0.10,1.0)], tstop=60),
 "B15_t40": dict(tp=[(0.15,1.0)], tstop=40), "B15_t60": dict(tp=[(0.15,1.0)], tstop=60),
 "H10_20_t60": dict(tp=[(0.10,0.5),(0.20,0.5)], tstop=60),
 "B10_무손절": dict(tp=[(0.10,1.0)], stop=None),
}
rows=[]
for e in Q.S:
    for nm,kw in EX.items():
        r=Q.sim2(e,**kw)
        if r is None: continue
        rows.append(dict(key=e["key"],ex=nm,out=r["out"],plan=r["plan"],inv=r["inv"],hold=r["i_exit"]-r["i_first"],nf=r["nfill"]))
R=pd.DataFrame(rows).merge(Q.F.reset_index(),on="key"); R=R[R.out!="진행중"]
R.to_csv(Q.L.R/"ipo_cond_results.csv",index=False)
def pf(x):
    w=x[x>0].sum(); l=-x[x<=0].sum(); return w/l if l>0 else np.inf
COND={"전체":R.key==R.key,"C1 상장→첫매수 3개월↓":R.d_list_first<=63,"C1 6개월↓":R.d_list_first<=126,"C1 12개월↓":R.d_list_first<=252,
 "C2 꼬리+10% 반등 있으면 제외":R.rb_h<0.10,"C2 종가+10% 반등 있으면 제외":R.rb_c<0.10,
 "C3 첫 매수가 상장일 저가 아래":R.first_below_listlow==True,"C3 위":R.first_below_listlow==False,
 "C1 6개월↓ + C2 종가":(R.d_list_first<=126)&(R.rb_c<0.10),"C1 12개월↓ + C2 종가":(R.d_list_first<=252)&(R.rb_c<0.10)}
out=[]
for cn,m in COND.items():
    for nm in EX:
        x=R[m&(R.ex==nm)]
        if len(x)==0: continue
        out.append(dict(cond=cn,ex=nm,n=len(x),win=(x.plan>0).mean(),pf=pf(x.plan),exp=x.plan.mean(),med=x.plan.median(),worst=x.plan.min(),pf_inv=pf(x.inv),
          pf2=pf(x.plan.sort_values(ascending=False).iloc[2:]) if len(x)>3 else np.nan, hold=x.hold.median()))
O=pd.DataFrame(out); O.to_csv(Q.L.R/"ipo_cond_table.csv",index=False)
pd.set_option("display.width",250)
print(O.round(3).to_string())
