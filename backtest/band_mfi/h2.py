# 240분봉 매수 3단 체크 단계별 비교 (최근 2년, 60분봉 단위 체결)
import pickle,sys
from core import *
P=pickle.load(open('/home/user/band/h.pkl','rb'))
def events(p,RT=30.,MT=10.):
    B,D=p['B'],p['D'];nb=len(B['c']);lb2=lag(np.fmax(D['bl'],D['el']));bl=lag(D['bl']);el=lag(D['el']);m=D['m'];ev=[]
    on=False;got=set();i0=None
    for i in range(80,nb-1):
        d=B['d'][i]
        if d<21:continue
        # 전날 종가가 20일선 위로 돌아왔으면 에피소드 끝
        if on and B['half'][i]==0 and D['c'][d-1]>=m[d-1]:on=False
        r,mf=B['rsi'][i],B['mfi'][i]
        if not on and B['l'][i]<=lb2[d]:
            on=True;got=set();i0=i;ev.append(('T',i,i0));got.add('T')
        if on:
            for k,ok in(('R',r<=RT),('RM',r<RT and mf<MT),('XM',r>=RT and mf<MT),('RMo',r<RT and mf<MT and B['mfi'][i-1]>=MT and B['rsi'][i-1]<RT),('M',mf<MT)):
                if ok and k not in got:got.add(k);ev.append((k,i,i0))
        elif r<RT and mf<MT and not(ev and ev[-1][0]=='NB' and i-ev[-1][1]<20):ev.append(('NB',i,i))
    return ev
def ctx(p):
    B,D=p['B'],p['D'];di=p['di'];n=len(p['c']);nan=np.full(n,np.nan)
    p['tm']=lag(D['m'])[di];p['tu']=lag(D['bu'])[di];p['teu']=lag(D['eu'])[di]
    x=np.zeros(n,dtype=np.int64);p['x0']=x.copy()
    ab=B['c']>B['m20'];p['ab']=ab;p['nan']=nan
def xs20(p,ib):
    """240분봉 20선 위로 올라선 뒤 처음 아래로 마감한 봉"""
    x=np.zeros(len(p['c']),dtype=np.int64);ab=p['ab'];a=np.flatnonzero(ab[ib+1:])
    if len(a):
        s=ib+1+a[0];b=np.flatnonzero(~ab[s+1:])
        if len(b):x[p['B']['lb'][s+1+b[0]]]=1
    return x
def run(p,ib,stop,ex,i0=None,ep=None,maxb=7*60):
    if i0 is None:i0=p['B']['lb'][ib]+1
    if i0>=len(p['c'])-1:return None
    if ep is None:ep=p['o'][i0]
    a=(p['o'],p['h'],p['l'],p['c'],i0,ep,stop)
    if ex=='m20':return sim(*a,p['nan'],p['nan'],1.,xs20(p,ib),maxb,False)
    if ex=='mid':return sim(*a,p['tm'],p['nan'],1.,p['x0'],maxb,False)
    if ex=='up':return sim(*a,p['tu'],p['nan'],1.,p['x0'],maxb,False)
    if ex=='half':return sim(*a,p['tm'],p['tu'],.5,p['x0'],maxb,False)
    if ex=='halfbe':return sim(*a,p['tm'],p['tu'],.5,p['x0'],maxb,True)
    if ex=='third':return sim(*a,p['tm'],p['tu'],1/3,p['x0'],maxb,False)
    if ex.startswith('d'):return sim(*a,p['nan'],p['nan'],1.,p['x0'],7*int(ex[1:])-1,False)
EX=['m20','mid','up','half','third','d5','d20'];ST=[0,.03,.05,.08,.12,.2]
def mktidx():
    # 같은 종목군을 똑같이 나눠 산 지수 (60분봉)
    s={k:pd.Series(p['c'],index=p['t']) for k,p in P.items() if k not in ETFS}
    f=pd.DataFrame(s);r=f.pct_change(fill_method=None).clip(-.5,.5).mean(axis=1).fillna(0);return (1+r).cumprod()
if __name__=='__main__':
    IX=mktidx();spy=pd.Series(P['SPY']['D']['c'],index=P['SPY']['D']['day']);s200=spy.rolling(200).mean()
    rows=[]
    for k,p in P.items():
        if p['bad'] or not(p['mem'].any() or k in ETFS or True):continue
        ctx(p);B,D=p['B'],p['D'];iv=IX.reindex(p['t']).ffill().values
        dL=lag(np.fmax(D['bl'],D['el']))
        for e,ib,i0b in [('T0',a,b) for q,a,b in events(p) if q=='T']+events(p):
            d=B['d'][ib];i0=B['lb'][ib]+1;ep=None
            if e=='T0':
                a=B['lb'][ib-1]+1;i0=a+int(np.argmax(p['l'][a:i0]<=dL[d]));ep=min(p['o'][i0],dL[d])
            if i0>=len(p['c'])-1:continue
            o=dict(tk=k,e=e,ib=ib,ep=p['o'][i0] if ep is None else ep,t=p['t'][i0],rsi=B['rsi'][ib],mfi=B['mfi'][ib],dv=D['dv'][d-1],a244=D['c'][d-1]>D['s244'][d-1] if d>244 else np.nan,dist=B['c'][ib]/D['m'][d-1]-1,mem=p['mem'][d-1],i0=i0,jt=lag(np.fmax(D['bl'],D['el']))[d],
                   bb=D['c'][d-1]*0+B['l'][ib]<=D['bl'][d-1],env=B['l'][ib]<=D['el'][d-1],wait=ib-i0b)
            for ex in EX:
                for s in ST:
                    if ex in('d5','d20') and s:continue
                    z=run(p,ib,s,ex,i0,o['ep']);kk=f'{ex}_{int(s*100)}'
                    if kk=='up_0':o['op']=z[2]==0
                    o[kk]=z[0]-COST
                    if s==0:o['xs_'+ex]=z[0]-(iv[z[1]]/iv[i0]*1. -1);o['hd_'+ex]=(z[1]-i0)/7
                    if kk=='half_0':o['mae'],o['mfe']=z[3],z[4]
            rows.append(o)
    # T0: 밴드 가격에 지정가로 바로 산 경우
    E=pd.DataFrame(rows);E['etf']=E.tk.isin(ETFS);E.to_pickle('/home/user/band/ev_h.pkl')
    # 아무 때나 산 비교 기준: 종목마다 13봉 간격
    rows=[]
    for k,p in P.items():
        if p['bad']:continue
        for ib in range(90,len(p['B']['c'])-2,13):
            dd=p['B']['d'][ib]
            o=dict(tk=k,mem=p['mem'][dd-1],dv=p['D']['dv'][dd-1],t=p['t'][p['B']['lb'][ib]+1])
            for ex in EX:
                for s in ST:
                    if ex in('d5','d20') and s:continue
                    z=run(p,ib,s,ex);o[f'{ex}_{int(s*100)}']=z[0]-COST
            rows.append(o)
    Q=pd.DataFrame(rows);Q['etf']=Q.tk.isin(ETFS);Q.to_pickle('/home/user/band/base_h.pkl')
    E=E[~E.etf&E.mem&(E.dv>2e7)];Q=Q[~Q.etf&Q.mem&(Q.dv>2e7)];print(E.tk.nunique(),E.t.min(),E.t.max())
    for ex in EX:
        print('==',ex);show([dict(e=e,**st(E[E.e==e][ex+'_0']),xs=E[E.e==e]['xs_'+ex].mean()*100,hd=E[E.e==e]['hd_'+ex].mean()) for e in('T0','T','R','RM','RMo','XM','M','NB')]+[dict(e='아무때',**st(Q[ex+'_0']))])
    for e in('T0','RM'):
        print('손절',e);show([dict(ex=ex,s=s,**st(E[E.e==e][f'{ex}_{int(s*100)}'])) for ex in('m20','half','up') for s in ST])
