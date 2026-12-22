# 계좌 시뮬레이션(일봉): 현금 30% 유지, 종목당 비중 고정, 신호 겹치면 거래대금 큰 순
import pickle
from d1 import *
P=pickle.load(open('d.pkl','rb'));Es=pd.read_pickle('Es.pkl');F=pd.read_pickle('env.pkl')
cal=P['SPY']['t'];cal=cal[cal>=np.datetime64('2010-01-01')];ci={d:i for i,d in enumerate(cal)}
CL=pd.DataFrame({k:pd.Series(p['c'],index=p['t']) for k,p in P.items() if k not in('CPWR','EP','PARA')}).reindex(cal).ffill()
col={k:i for i,k in enumerate(CL.columns)};C=CL.values
def port(ev,ex,stop,slots,w):
    byd={}
    for r in ev.itertuples():
        d=P[r.tk]['t'][r.i+1];byd.setdefault(ci[d],[]).append((-r.dv,r.tk,r.i))
    cash=1.;pos=[];eq=np.empty(len(cal));held=set();nt=0;wins=0
    for j in range(len(cal)):
        keep=[]
        for q in pos:
            if q[1]<=j:cash+=q[2]*(1+q[3]-COST);held.discard(q[0]);nt+=1;wins+=q[3]>COST
            else:keep.append(q)
        pos=keep;val=cash+sum(q[2]*C[j,col[q[0]]]/q[4] for q in pos)
        for _,k,i in sorted(byd.get(j,[])):
            if len(pos)>=slots:break
            if k in held:continue
            z=run(P[k],i,stop,ex);p=P[k];x=z[1];xd=ci.get(p['t'][x],len(cal)) if z[2] else len(cal)+1
            a=min(w*val,cash-.3*val)
            if a<=w*val*.5:break
            cash-=a;pos.append((k,xd if xd>j else j+1,a,z[0],p['o'][i+1]));held.add(k)
        eq[j]=cash+sum(q[2]*C[j,col[q[0]]]/q[4] for q in pos)
    return eq,nt,wins/max(nt,1)
def rep(n,eq,nt=0,wr=0):
    y=(cal[-1]-cal[0]).astype(int)/365.25;e=pd.Series(eq,index=pd.DatetimeIndex(cal));r=e.pct_change().dropna();yr=e.resample('YE').last().pct_change();return dict(n=n,cagr=(eq[-1]/eq[0])**(1/y)*100-100,mdd=(e/e.cummax()-1).min()*100,sharpe=r.mean()/r.std()*252**.5,trades=nt,win=wr*100,worst_y=yr.min()*100)
if __name__=='__main__':
    spy=CL['SPY'].values;R_=[rep('SPY 보유',spy/spy[0]),rep('SPY 70%+현금30%',np.cumprod(1+.7*np.r_[0,np.diff(spy)/spy[:-1]]))]
    out={'SPY':spy/spy[0]};EV={'밴드터치':Es[Es.e=='T'],'밴드+RSI30':Es[Es.e=='R'],'3단체크(대용)':Es[Es.e=='RM'],'엔벨-10%':F[F.w==.1]}
    for n,ev in EV.items():
        for ex in('m10','mid','up','third'):
            for s in(0,.05,.03):
                eq,nt,wr=port(ev,ex,s,14,.05);R_.append(rep(f'{n}|{ex}|손절{int(s*100)}',eq,nt,wr));out[f'{n}|{ex}|{int(s*100)}']=eq
    show(R_);pickle.dump((cal,out),open('port.pkl','wb'))
