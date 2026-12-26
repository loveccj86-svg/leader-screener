import sys,pickle,json
from an import *
MAIN={'QQQ':('etf','QQQ'),'SPY':('etf','SPY'),'SOXX':('etf','SOXX'),'BTC4h':('crypto','BTCUSDT'),'ETH4h':('crypto','ETHUSDT'),'BTC일':('etf','BTC-USD'),'나스닥지수':('idx','^IXIC'),'코스피':('idx','^KS11'),'코스닥':('idx','^KQ11')}
from an import D as _
P={k:pickle.load(open(k+'.pkl','rb')) for k in('etf','crypto','idx')}
def eq(A,z,side=1):
    c,o=A['c'],A['o'];n=len(c);r=np.zeros(n)
    for a in z.itertuples():
        for k in range(a.e,a.x+1):
            p0=o[k] if k==a.e else c[k-1];p1=(o[k] if a.why==1 and k==a.x else c[k]) if k==a.x else c[k]
            r[k]+=side*(p1/p0-1)
        r[a.e]-=COST
    g=np.cumprod(1+r);y=(A['t'][-1]-A['t'][60])/np.timedelta64(1,'D')/365.25;b=c[60:]/c[60]
    f=lambda g:(round((g[-1]**(1/y)-1)*100,1),round((g/np.maximum.accumulate(g)-1).min()*100,1))
    return dict(cagr=f(g)[0],mdd=f(g)[1],hold_cagr=f(b)[0],hold_mdd=f(b)[1],expo=round(sum(z.x-z.e)/(n-60)*100))
print('## 계좌 / 비교: EMA7-20 교차만');L=[]
for n,(p,t) in MAIN.items():
    A,I=P[p][t];z=run(A,I);L.append(dict(mk=n,k='삼각형',**{q:v for q,v in st(z.r).items() if q in('n','win','rr','pf','exp')},**eq(A,z)))
    z=run(A,I,'b','s');L.append(dict(mk=n,k='점수4',**{q:v for q,v in st(z.r).items() if q in('n','win','rr','pf','exp')},**eq(A,z)))
    u=I['e7']>I['e20'];J=dict(tl=u&~np.r_[True,u[:-1]],ts=~u&np.r_[False,u[:-1]]);J['tl'][:60]=J['ts'][:60]=False
    z=run(A,J);L.append(dict(mk=n,k='EMA교차만',**{q:v for q,v in st(z.r).items() if q in('n','win','rr','pf','exp')},**eq(A,z)))
show(L)
print('## 손절');L=[]
for n in('QQQ','SPY','BTC4h','ETH4h','코스피'):
    A,I=P[MAIN[n][0]][MAIN[n][1]];z0=run(A,I);w,l=z0[z0.r>0],z0[z0.r<=0]
    print(n,'이긴 거래 낙폭 중앙/하위10%/최악',(w.mae.quantile([.5,.1,0])*100).round(1).tolist(),'진 거래',(l.mae.quantile([.5,.1,0])*100).round(1).tolist())
    for s in(0,.02,.03,.05,.08,.12,.15):
        z=run(A,I,stop=s);L.append(dict(mk=n,stop=s,**{q:v for q,v in st(z.r).items() if q in('n','win','rr','pf','exp','med','worst')},cutwin=int((w.mae<=-s).sum()) if s else 0,**eq(A,z)))
show(L)
print('## 기간');L=[]
for n,cuts in(('QQQ',('1999','2008','2016','2021','2027')),('SPY',('1993','2008','2016','2021','2027')),('BTC4h',('2017','2020','2022','2024','2027')),('ETH4h',('2017','2020','2022','2024','2027'))):
    A,I=P[MAIN[n][0]][MAIN[n][1]];z=run(A,I);z['t']=pd.DatetimeIndex(A['t'])[z.e];z['b']=base(A,z,1)
    for a,b in zip(cuts,cuts[1:]):
        q=z[(z.t>=a)&(z.t<b)];L.append(dict(mk=n,p=a+'~',**{k:v for k,v in st(q.r).items() if k in('n','win','rr','pf','exp')},ex=round((q.r-q.b).mean()*100,2)))
    for nm,m in(('200봉선 위',None),('200봉선 아래',None)):
        m2=pd.Series(A['c']).rolling(200).mean().values;f=(A['c']>m2)[z.i] if '위' in nm else (A['c']<=m2)[z.i];q=z[f];L.append(dict(mk=n,p=nm,**{k:v for k,v in st(q.r).items() if k in('n','win','rr','pf','exp')},ex=round((q.r-q.b).mean()*100,2)))
show(L)
print('## 신뢰도')
for n in('QQQ','SPY','BTC4h','ETH4h'):
    A,I=P[MAIN[n][0]][MAIN[n][1]];z=run(A,I);r=z.r.values;w=(r>0).sum();b=rng.beta(1+w,1+len(r)-w,40000);m=r[rng.integers(0,len(r),(10000,len(r)))].mean(1);t=np.prod(1+r[rng.integers(0,len(r),(10000,10))],1)-1
    p=w/len(r);rr=st(r)['rr'];k=p-(1-p)/rr
    # 무작위 진입: 같은 횟수·같은 보유 기간, 시작만 무작위
    h=(z.x-z.e).clip(lower=1).values;o=A['o'];PF=[];EX=[]
    for _i in range(5000):
        s=(60+rng.random(len(h))*(len(o)-61-h)).astype(int);q=o[s+h]/o[s]-1-COST;PF.append(q[q>0].sum()/-q[q<=0].sum());EX.append((q>0).mean())
    print(n,'승률90%',np.percentile(b,[5,95]).round(3),'P>50%',round((b>.5).mean(),3),'평균하위5%',round(np.percentile(m,5)*100,2),'평균<0',round((m<0).mean(),3),'10회손실확률',round((t<0).mean(),2),'10회하위5%',round(np.percentile(t,5)*100,1),'켈리',round(k,3),'무작위PF 중앙',round(np.median(PF),2),'무작위승률',round(np.mean(EX),3),'무작위가 더 좋을 확률',round((np.array(PF)>=st(r)['pf']).mean(),3))
