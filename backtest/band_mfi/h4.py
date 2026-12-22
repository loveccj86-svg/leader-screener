# 240분봉 규칙 계좌 시뮬(2024-03~2026-12) + 자료 규칙 그대로 묶음
import pickle
from h2 import *
E=pd.read_pickle('ev_h.pkl');E=E[~E.etf&E.mem&(E.dv>2e7)]
for e in('T0','RM'):show([dict(e=e,k=k,**st(E[E.e==e][k])) for k in('third_0','third_3','third_5','half_3','half_5','m20_3','m20_5')])
CL=pd.DataFrame({k:pd.Series(p['D']['c'],index=p['D']['day']) for k,p in P.items() if not p['bad']}).ffill();cal=CL.index.values;ci={d:i for i,d in enumerate(cal)};col={k:i for i,k in enumerate(CL.columns)};C=CL.values
s0=ci[np.datetime64('2024-03-22')]
def port(ev,ex,stop,slots=14,w=.05):
    by={}
    for r in ev.itertuples():by.setdefault(ci[np.datetime64(r.t,'D')],[]).append((-r.dv,r.tk,r.ib,r.i0,r.ep))
    cash=1.;pos=[];eq=[];nt=0
    for j in range(s0,len(cal)):
        k_=[]
        for q in pos:
            if q[1]<=j:cash+=q[2]*(1+q[3]-COST);nt+=1
            else:k_.append(q)
        pos=k_;val=cash+sum(q[2]*C[j,col[q[0]]]/q[4] for q in pos)
        for _,k,ib,i0,ep in sorted(by.get(j,[])):
            if len(pos)>=slots or any(q[0]==k for q in pos):continue
            p=P[k];ctx(p) if 'x0' not in p else 0;z=run(p,ib,stop,ex,i0,ep);a=min(w*val,cash-.3*val)
            if a<.5*w*val:break
            xd=ci[np.datetime64(p['t'][z[1]],'D')] if z[2] else len(cal)+1
            if xd==j:cash+=a*(z[0]-COST);nt+=1;continue
            cash-=a;pos.append((k,xd,a,z[0],ep))
        eq.append(cash+sum(q[2]*C[j,col[q[0]]]/q[4] for q in pos))
    e=pd.Series(eq);y=len(e)/252;return dict(cagr=(e.iloc[-1]**(1/y)-1)*100,mdd=(e/e.cummax()-1).min()*100,trades=nt)
R_=[]
sp=CL['SPY'].iloc[s0:];y=len(sp)/252;R_.append(dict(n='SPY',cagr=((sp.iloc[-1]/sp.iloc[0])**(1/y)-1)*100,mdd=(sp/sp.cummax()-1).min()*100))
for e in('T0','R','RM'):
    for ex in('third','m20','up','mid'):
        for s in(0,.03,.05):R_.append(dict(n=f'{e}|{ex}|{int(s*100)}',**port(E[E.e==e],ex,s)))
show(R_)
