# 주봉 ETF·대형주: 신뢰구간, 연도, 2008년 스트레스, 비중
from d4b import cboot
import pickle
from core import *
W=pd.read_pickle('weekly.pkl');T=W[W.e=='T']
for nm,f in(('ETF',T.etf.astype(bool)),('대형1~30',T.rk<=30),('SPY·QQQ만',T.tk.isin(['SPY','QQQ']))):
    a=T[f];o=st(a.mid_0);r=a.mid_0.values;s=np.random.default_rng(0).choice(r,(10000,10)).sum(1)
    print(nm,len(a),'서로 다른 달',a.t.dt.to_period('M').nunique(),{k:round(float(v),2) for k,v in o.items()},'기대값 90%',cboot(a,'mid_0',key='M'),'초과',cboot(a,'xs_mid',key='M'),'최악',round(r.min(),3),'10회 손실확률',(s<0).mean());print(a.groupby(a.t.dt.year).mid_0.agg(['size','mean','min']).round(3).T.to_string())
P=pickle.load(open('d.pkl','rb'))
print('2008~09 스트레스')
for k in('SPY','QQQ','SOXX','SMH','XLK'):
    p=P[k];q=pd.DataFrame({n:p[n] for n in 'ohlc'},index=pd.DatetimeIndex(p['t'])).groupby(pd.Grouper(freq='W-FRI')).agg(dict(o='first',h='max',l='min',c='last')).dropna();c=q.c.values;m,bl,_,el,_=bands(c);lo=lag(np.fmax(bl,el));on=False;N=np.full(len(c),np.nan)
    for i in range(20,110):
        if on and c[i-1]>=m[i-1]:on=False
        if not on and q.l.values[i]<=lo[i]:on=True;z=sim(q.o.values,q.h.values,q.l.values,c,i+1,q.o.values[i+1],0,lag(m),N,1.,np.zeros(len(c),dtype=np.int64),52,False);print(k,q.index[i].date(),round(z[0]*100,1),'평가손',round(z[3]*100,1),z[1]-i,'주')
