# 재점검: 원작자 앱처럼 24시간 240분봉(한국 02·06·10·14·18·22시 시작, 하루 6개)을 만들어 지표 계산
# 밤 시간(뉴욕 20~04시)은 자료가 없어 직전 종가 그대로(거래량 0)로 둔다. 체결은 다음 정규장 60분봉 시가.
import pickle, sys
import h2
from h2 import *
def build(p, x):
    """p: 정규장 자료(h.pkl), x: 시간외 60분봉 → 240분봉 지표와, 봉이 끝난 뒤 첫 정규장 60분봉 번호"""
    t=np.r_[p['t'].astype('datetime64[ns]'),x.t.values.astype('datetime64[ns]')]
    o,h,l,c=[np.r_[p[a],x[b].values.astype(float)] for a,b in zip('ohlc',('Open','High','Low','Close'))];v=np.r_[p['v'],x.Volume.values.astype(float)]
    j=np.argsort(t,kind='stable');t,o,h,l,c,v=[a[j] for a in(t,o,h,l,c,v)]
    ny=pd.DatetimeIndex(t).tz_localize('America/New_York',ambiguous=True,nonexistent='shift_forward')
    k=ny.tz_convert('Asia/Seoul').tz_localize(None);b=((k-pd.Timedelta(hours=2)).floor('4h')+pd.Timedelta(hours=2)).values
    g=pd.DataFrame(dict(b=b,o=o,h=h,l=l,c=c,v=v)).groupby('b').agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'),v=('v','sum'))
    # 거래일 D 의 구간 = 전날 20:00 ~ D 20:00 (뉴욕). 그 안에 시작하는 봉을 모두 채운다
    s=[]
    d0=pd.DatetimeIndex(p['D']['day'].astype('datetime64[ns]'))
    a=(d0-pd.Timedelta(hours=4)).tz_localize('America/New_York').tz_convert('Asia/Seoul').tz_localize(None)
    f=(a-pd.Timedelta(hours=2)).ceil('4h')+pd.Timedelta(hours=2)
    full=np.unique(np.concatenate([(f+pd.Timedelta(hours=4*q)).values for q in range(6)]))
    g=g.reindex(np.union1d(full,g.index.values));g['c']=g.c.ffill();z=g.o.isna()
    for q in 'ohl':g[q]=g[q].where(~z,g.c)
    g['v']=g.v.fillna(0);g=g.dropna()
    end=(pd.DatetimeIndex(g.index)+pd.Timedelta(hours=4)).tz_localize('Asia/Seoul').tz_convert('America/New_York').tz_localize(None).values
    W=dict(k=g.index.values,c=g.c.values,l=g.l.values,rsi=rsi(g.c.values,14),mfi=mfi(g.h.values,g.l.values,g.c.values,g.v.values,14))
    W['i0']=np.searchsorted(p['t'].astype('datetime64[ns]'),end-np.timedelta64(30,'m'))  # 봉 끝난 뒤(±30분) 첫 정규장 60분봉
    return W
def load():
    H=raw('hp');return {k:g for k,g in H.groupby('tk')}
if __name__=='__main__':
    X=load();O={}
    for k,p in P.items():
        if k in X and not p['bad']:O[k]=build(p,X[k])
    pickle.dump(O,open('w24.pkl','wb'),4);print(len(O),'/',len(P))
    w=O['ONDS'];m=w['k']>=np.datetime64('2026-12-08T10');print(pd.DataFrame({q:w[q][m] for q in('k','c','l','rsi','mfi')}).round(1).to_string())
