# 장기 추세선 하단 찾기 (국내·미국 공용). 최근 26주를 가리고 선을 고른 뒤 지금 위치를 본다.
# 종목마다 ① 3개 시기 이상 닿은 선 중 최고 ② 2개 시기만 닿은 선 중 최고, 이렇게 둘까지 고르고 하단에 있으면 ①을 먼저 쓴다.
import numpy as np,pandas as pd
from multiprocessing import Pool
TOL=.07; K=10
def piv(l):
    n=len(l); return [i for i in range(3,n) if l[i]==l[max(0,i-K):i+K+1].min()]
def touches(dl,dh):
    z=dl<=np.log(1+TOL); near=np.flatnonzero(z); far=np.flatnonzero((dh>=np.log(1.25))&~z); out=[]
    if not len(near): return out
    # 두 닿음 사이에 고가가 선 +25% 위로 간 주가 있으면 새 닿음
    grp=np.searchsorted(far,near); 
    for g in np.unique(grp):
        q=near[grp==g]; out.append(int(q[dl[q].argmin()]))
    return out
def eras(T):
    E=[[T[0]]]
    for t in T[1:]: 
        if t-E[-1][-1]>=78: E.append([t])
        else: E[-1].append(t)
    return E
def line(w):
    n=len(w); m=n-26
    if n<52*8: return None
    l,h,c=[np.log(w[k].values.astype(float)) for k in('Low','High','Close')]; P=piv(l[:m]); best={}
    for a,i in enumerate(P):
        if m-i<52*7: break
        for j in P[a+1:]:
            if j-i<104: continue
            s=(l[j]-l[i])/(j-i); g=np.exp(s*52.18)-1
            if g<.03 or g>.35: continue
            X=l[i]+s*(np.arange(i,m)-i); D0=l[i:m]-X; C0=c[i:m]-X
            if D0.min()<np.log(.80)-.02: continue
            for off in (0,-.02,.02):
                dl=D0-off; br=int((C0-off<np.log(.93)).sum())
                if br>.01*(m-i) or dl.min()<np.log(.80): continue
                T=touches(dl,h[i:m]-X-off)
                if len(T)<2: continue
                E=eras(T); sp=(T[-1]-T[0])/52.18; ne=len(E)
                if ne<2 or sp<(5 if ne>=3 else 3): continue
                err=np.mean([abs(dl[t]) for t in T]); sc=min(len(T),8)*1.5+sp*.35-err*40-br*.2; k=3 if ne>=3 else 2
                if k not in best or sc>best[k]['sc']: best[k]=dict(sc=sc,i=i,s=s,b=l[i]+off,g=g,nt=len(T),era=ne,E=[[t+i for t in e] for e in E],br=br,err=err,sp=sp)
    for k in(3,2):
        b=best.get(k)
        if not b: continue
        i=b['i']; ln=b['b']+b['s']*(np.arange(i,n)-i); x=c[i:]-ln; b['now']=np.exp(x[-1])-1; b['minc']=np.exp(x[-26:].min())-1; b['yrs']=(n-1-i)/52.18; b['lp']=float(np.exp(ln[-1])); b['px']=float(w.Close.iloc[-1]); b['dd']=np.exp(c[-1]-h.max())-1
        b['E']=[min(e,key=lambda t:l[t]) for e in b['E']]
        if -.07<=b['now']<=.10: return b
    return dict(era=0,any=bool(best))
def run(W):   # W: {code: 주봉}
    k=list(W)
    with Pool(4) as p: B=p.map(line,[W[c] for c in k],chunksize=8)
    long=sum(b is not None for b in B); has=sum(b is not None and (b['era']>0 or b['any']) for b in B)
    R=pd.DataFrame([dict(code=c,**b) for c,b in zip(k,B) if b and b['era']>0]); return R,long,has
