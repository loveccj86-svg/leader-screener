# 재점검 본계산: 24시간 240분봉 기준 3단 체크 (원작자 앱과 같은 방식)
import pickle
from h2 import *
from d4b import cboot
O=pickle.load(open('w24.pkl','rb'));IX=mktidx();EXS=('mid','up','m20','third','d5','d20')
def sig(p,w,RT,MT=10.,look=5):
    """MFI가 MT 아래로 새로 급락한 구간마다: 통과(RSI<=RT가 먼저 또는 동시에), 늦은 통과(나중에 RSI 도착), 금지(급락 첫 봉에 RSI>RT)
    전제: 최근 look 거래일 안에 정규장 저가가 전날 일봉 밴드(볼밴 또는 엔벨) 하단에 닿음"""
    D=p['D'];lo=lag(np.fmax(D['bl'],D['el']));n=len(D['c']);di=p['di'];r,m,i0=w['rsi'],w['mfi'],w['i0'];ev=[]
    # 60분봉마다 '가장 최근에 밴드에 닿은 날'
    t60=np.where(p['l']<=lo[di],di,-99);last=np.maximum.accumulate(t60)
    run_=False;armed=False;nb=len(r);j=90
    for j in range(90,nb):
        if i0[j]>=len(p['c'])-1 or i0[j]<1:continue
        if not run_ and m[j]<MT and m[j-1]>=MT:run_=True;done=False;first=j
        elif run_ and m[j]>=20:run_=False
        if not run_ or m[j]>=MT:continue
        d=di[i0[j]-1];tb=di[i0[j]]-last[i0[j]-1]<=look
        if d<25 or not tb:continue
        if j==first:
            k='PASS' if r[j]<=RT else 'BAN';ev.append((k,j))
            if k=='PASS':ev.append(('ALL',j));done=True;ev.append(('FIRST',j)) if r[max(0,j-12):j].min()<=RT else None
        elif not done and r[j]<=RT:ev.append(('LATE',j));ev.append(('ALL',j));done=True
    return ev
def rec(p,w,j,iv,tk,e):
    i0=int(w['i0'][j]);d=p['di'][i0];D=p['D']
    o=dict(tk=tk,e=e,i0=i0,t=p['t'][i0],rsi=w['rsi'][j],mfi=w['mfi'][j],mem=p['mem'][d-1],dv=D['dv'][d-1],ep=p['o'][i0])
    ib=max(0,int(np.searchsorted(p['B']['lb'],i0)-1))
    for ex in EXS:
        for s in(ST if ex in('mid','up','third') else [0]):
            z=run(p,ib,s,ex,i0,p['o'][i0]);o[f'{ex}_{int(s*100)}']=z[0]-COST
            if s==0:o['xs_'+ex]=z[0]-(iv[z[1]]/iv[i0]-1);o['x_'+ex]=z[1]
            if ex=='up' and s==0:o['mae']=z[3]
    if i0+35<len(p['c']):o['hi5']=p['h'][i0:i0+35].max()/p['o'][i0]-1;o['lo5']=p['l'][i0:i0+35].min()/p['o'][i0]-1
    return o
def make(RT,MT=10.,look=5):
    R=[]
    for k,w in O.items():
        p=P[k]
        if p['bad'] or k in ETFS:continue
        ctx(p);iv=IX.reindex(p['t']).ffill().values
        for e,j in sig(p,w,RT,MT,look):R.append(rec(p,w,j,iv,k,e))
    return pd.DataFrame(R)
if __name__=='__main__':
    Q=pd.read_pickle('base_h.pkl');Q=Q[~Q.etf&Q.mem&(Q.dv>2e7)];Q=Q[Q.tk.isin(O)]
    f=lambda x:x[x.mem&(x.dv>2e7)]
    for RT in(30,33,35):
        E=make(RT);E.to_pickle(f'ev24_{RT}.pkl');X=f(E);print('##### RSI 기준',RT,'기간',X.t.min(),X.t.max(),X.tk.nunique())
        for ex in('mid','up','m20','third','d5'):
            print('==',ex);show([dict(e=e,**st(X[X.e==e][ex+'_0']),xs=X[X.e==e]['xs_'+ex].mean()*100,xs90=str(cboot(X[X.e==e],'xs_'+ex)[0])) for e in('ALL','PASS','FIRST','LATE','BAN')]+([dict(e='아무때',**st(Q[ex+'_0']))] if ex+'_0' in Q else []))
        a=X[X.e=='ALL'];print('연도');show([dict(y=y,**st(z.up_0),xs=z.xs_up.mean()*100) for y,z in a.groupby(a.t.dt.year)])
        for ex in('up','third'):print('손절',ex);show([dict(s=s,**st(a[f'{ex}_{int(s*100)}'])) for s in ST])
        w=a[a.up_0>0];print('잘리는 이긴 거래',{s:round((w.mae<=-s).mean(),3) for s in ST[1:]})
        print('5일 안',{e:{q:round(v,3) for q,v in dict(u3=(z.hi5>=.03).mean(),u5=(z.hi5>=.05).mean(),d3=(z.lo5<=-.03).mean(),d5=(z.lo5<=-.05).mean()).items()} for e,z in X.dropna(subset=['hi5']).groupby('e')})
        W=sorted(set(X.t.dt.to_period('W')));b=X[X.e=='BAN']
        for c in('mid_0','up_0','xs_mid','xs_up'):
            g=lambda d:d.groupby(d.t.dt.to_period('W'))[c].agg(['sum','count']).reindex(W).fillna(0).values
            A,Z=g(X[X.e=='PASS']),g(b);i=np.random.default_rng(0).integers(0,len(W),(4000,len(W)));d=A[i,0].sum(1)/A[i,1].sum(1)-Z[i,0].sum(1)/Z[i,1].sum(1);print('통과-금지',c,round((X[X.e=='PASS'][c].mean()-b[c].mean())*100,2),np.percentile(d*100,[5,95]).round(2),'나을 확률',(d>0).mean().round(3))
        y=E[~E.mem&(E.dv>2e7)&(E.e=='ALL')];print('S&P 밖(관심 종목 등)',y.tk.nunique());show([dict(k=ex,**st(y[ex+'_0']),xs=y['xs_'+ex].mean()*100) for ex in('mid','up')]+[dict(k='금지 '+ex,**st(E[~E.mem&(E.dv>2e7)&(E.e=='BAN')][ex+'_0'])) for ex in('mid','up')])
    print('ONDS',E[E.tk=='ONDS'][['e','t','rsi','mfi','ep','up_0']].tail(8))
    # 24시간 봉과 정규장 봉 신호가 얼마나 겹치나
    old=pd.read_pickle('ev_h.pkl');old=old[(old.e=='RM')&old.mem&(old.dv>2e7)&~old.etf];n=f(pd.read_pickle('ev24_30.pkl'));n=n[n.e=='ALL']
    kn=set(zip(n.tk,n.t.dt.date));near=lambda r:any((r.tk,(r.t+pd.Timedelta(days=q)).date()) in kn for q in(-3,-2,-1,0,1,2,3));print('기존 신호',len(old),'중 새 신호와 3일 안에 겹침',round(np.mean([near(r) for r in old.itertuples()]),3),'새 신호',len(n))
