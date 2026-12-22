# 반기마다 그때까지 자료로만 추세선을 고르고(3번↑ 최고 / 2번 최고), 다음 26주 동안 선 하단에 닿은 주를 찾는다
import pickle,sys,numpy as np,pandas as pd
from multiprocessing import Pool
from scan import piv,touches,eras,TOL
MK=sys.argv[1]; W,M,NM=pickle.load(open(MK+'.pkl','rb')); START=dict(kr='2004-01-01',us='1992-01-01')[MK]; RK=dict(kr=300,us=500)[MK]
def fit(l,h,c,m,P):
    best={}
    for a,i in enumerate(P):
        if m-i<52*7: break
        for j in P[a+1:]:
            if j-i<104: continue
            s=(l[j]-l[i])/(j-i); g=np.exp(s*52.18)-1
            if g<.03 or g>.35: continue
            X=l[i]+s*(np.arange(i,m)-i); D0=l[i:m]-X
            if D0.min()<np.log(.80)-.02: continue
            C0=c[i:m]-X
            for off in(0,-.02,.02):
                dl=D0-off; br=int((C0-off<np.log(.93)).sum())
                if br>.01*(m-i) or dl.min()<np.log(.80): continue
                T=touches(dl,h[i:m]-X-off)
                if len(T)<2: continue
                ne=len(eras(T)); sp=(T[-1]-T[0])/52.18
                if ne<2 or sp<(5 if ne>=3 else 3): continue
                sc=min(len(T),8)*1.5+sp*.35-np.mean([abs(dl[t]) for t in T])*40-br*.2; k=3 if ne>=3 else 2
                if k not in best or sc>best[k][0]: best[k]=(sc,i,s,l[i]+off,ne)
    return best
def one(c):
    w=W[c]; mo=M[c]; n=len(w); out=[]
    if n<416: return out
    l,h,cl=[np.log(w[k].values.astype(float)) for k in('Low','High','Close')]; full=piv(l); D=w.index
    for t0 in pd.date_range(START,'2026-12-31',freq='6MS'):
        m=int(D.searchsorted(t0))
        if m<416 or m>=n: continue
        z=mo.index.searchsorted(t0)-1
        if z<0 or not mo.rk.iloc[z]<=RK: continue
        P=[i for i in full if i<=m-11]+[i for i in range(max(3,m-10),m) if l[i]==l[max(0,i-10):m].min()]
        e=int(D.searchsorted(t0+pd.DateOffset(months=6)))
        for k,(sc,i,s,b,ne) in fit(l,h,cl,m,P).items():
            x=np.arange(m,min(e,n)); ln=b+s*(x-i); ok=(l[x]-ln<=np.log(1+TOL))&(cl[x]-ln>=np.log(.93))
            if ok.any(): q=int(np.flatnonzero(ok)[0]); out.append((c,D[x[q]],k,ne,i,s,b,int(x[q]),float(np.exp(ln[q]))))
    return out
if __name__=='__main__':
    ks=[c for c in W if (M[c].rk<=RK).any() and len(W[c])>=416]; print(len(ks))
    with Pool(4) as p: R=sum(p.map(one,ks,chunksize=8),[])
    R=pd.DataFrame(R,columns='c w k ne i s b wi lv'.split()); R.to_pickle(MK+'_t.pkl'); print(len(R),R.c.nunique(),R.k.value_counts().to_dict())
