import numpy as np, pandas as pd
import ipo_broad as BR
COST=0.0023
rng=np.random.default_rng(3)
def pf(x):
    x=np.asarray(x); w=x[x>0].sum(); l=-x[x<=0].sum(); return w/l if l>0 else np.inf
def one(o,h,l,c,i,tp,ts,astop=None):
    """i일 종가 매수 → 다음날부터 +tp 지정가(시가가 위면 시가), ts일 뒤 종가, astop 평단 종가 손절"""
    p=c[i]
    for j in range(i+1,min(len(c),i+1+ts)):
        if astop and c[j]<=p*(1-astop): return c[j]/p-1-COST
        if h[j]>=p*(1+tp): return max(p*(1+tp),o[j])/p-1-COST
    j=min(len(c)-1,i+ts); return c[j]/p-1-COST
# 1) 아무 날 기준: 같은 종목 상장 후 2년 안 아무 날, 고점 대비 -55~-65% 사이였던 날 / 아무 날
res={"아무날":[],"아무날_-55~-65%구간":[]}
for e in BR.EV:
    X=e["S"]; o,h,l,c=X["o"],X["h"],X["l"],X["c"]; n=min(len(c)-1,504)
    rm=np.maximum.accumulate(h)
    for i in rng.integers(1,n,20):
        res["아무날"].append(one(o,h,l,c,i,0.10,40))
    zone=[i for i in range(1,n) if 0.35<=c[i]/rm[i]<=0.45]
    for i in (rng.choice(zone,min(10,len(zone)),replace=False) if zone else []):
        res["아무날_-55~-65%구간"].append(one(o,h,l,c,i,0.10,40))
for k,v in res.items(): v=np.array(v); print(k,len(v),f"win {(v>0).mean():.2f} PF {pf(v):.2f} avg {v.mean()*100:+.2f}%")
# 2) 상장일 저가 첫 종가 이탈 → n일 뒤 종가 매수
rows=[]
for e in BR.EV:
    X=e["S"]; o,h,l,c=X["o"],X["h"],X["l"],X["c"]; L0=l[0]
    b=next((i for i in range(1,min(len(c),504)) if c[i]<L0),None)
    if b is None: continue
    dd=c[b]/np.max(h[:b+1])-1
    for lag in (0,1,2,3,5):
        i=b+lag
        if i+1>=len(c): continue
        rows.append(dict(key=e["key"],core=e["core"],lag=lag,dd=dd,r10_40=one(o,h,l,c,i,0.10,40),r5_20=one(o,h,l,c,i,0.05,20),
            mx5=h[i+1:i+6].max()/c[i]-1 if i+6<=len(c) else np.nan, mx10=h[i+1:i+11].max()/c[i]-1 if i+11<=len(c) else np.nan,
            r10=c[min(len(c)-1,i+10)]/c[i]-1, r20=c[min(len(c)-1,i+20)]/c[i]-1))
B=pd.DataFrame(rows); B.to_csv("results_lh/ipo_listlow_break.csv",index=False)
for (core,lag),g in B.groupby(["core","lag"]):
    print("핵심" if core else "나머지",lag,len(g),f"+10%/40일 win {(g.r10_40>0).mean():.2f} PF {pf(g.r10_40):.2f} | 5일 최대반등 중앙 {g.mx5.median()*100:.1f}% ≥10% {(g.mx5>=0.10).mean():.2f} | 10일 뒤 중앙 {g.r10.median()*100:+.1f}% 20일 뒤 {g.r20.median()*100:+.1f}%")
# 아무 날 5일 최대반등 기준
mx=[]
for e in BR.EV:
    X=e["S"]; h,c=X["h"],X["c"]
    for i in rng.integers(1,min(len(c)-7,504),20): mx.append(h[i+1:i+6].max()/c[i]-1)
mx=np.array(mx); print("아무날 5일 최대반등 중앙",np.median(mx)*100,"≥10%",(mx>=0.10).mean())
