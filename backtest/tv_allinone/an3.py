# 부속 요소(오더블록·피보·RSI 다이버전스)와 시간봉 정리, 국장 최근
import sys,pickle
from an import *
def piv(x,n,lo):
    s=pd.Series(x);m=(s.rolling(2*n+1).min() if lo else s.rolling(2*n+1).max()).values;v=np.r_[np.full(n,np.nan),x[:-n]];return np.where(v==m,v,np.nan)
def extra(A,I):
    o,h,l,c=[A[k] for k in 'ohlc'];n=len(c);z=np.zeros(n,bool)
    # RSI 상승 다이버전스: 5봉 뒤 확정
    pl=piv(I['rsi'],5,True);d=z.copy();lp=lr=np.nan
    for i in np.where(~np.isnan(pl))[0]:
        a,b=l[i-5],I['rsi'][i-5]
        if a<lp and b>lr:d[i]=True
        lp,lr=a,b
    d[:60]=False;I['div']=d
    # 상승 오더블록: 삼각형+거래량1.5배 → 직전 봉 고저 상자. 그 뒤 처음으로 상자 위쪽에 닿은 봉
    ob=z.copy();sl=np.full(n,np.nan);box=None
    for i in range(60,n):
        if box is not None:
            if l[i]<=box[0] and i>box[2]+1 and c[i]>=box[1]: ob[i]=True;sl[i]=box[1];box=None
            elif c[i]<box[1] or i-box[2]>120:box=None
        if I['tl'][i] and I['rv'][i]>1.5:box=(h[i-1],l[i-1],i)
    I['ob']=ob;I['obsl']=sl
    hh=pd.Series(h).rolling(100).max().values;ll=pd.Series(l).rolling(100).min().values
    hi=pd.Series(h).rolling(100).apply(np.argmax,raw=True).values;li=pd.Series(l).rolling(100).apply(np.argmin,raw=True).values
    f=hh-(hh-ll)*.618;up=hi>li;t=up&(l<=f)&(np.r_[np.nan,c[:-1]]>np.r_[np.nan,f[:-1]])&(c>=f);t[:100]=False;I['fib']=t
if __name__=='__main__':
    if w in('hourly','kr'):
        D={k:v for k,v in D.items() if np.nanmax(np.abs(np.log(v[0]['c'][1:]/v[0]['c'][:-1])))<(.45 if w=='hourly' else 9)}
        print(w,len(D));L=[line(n,pool(D,**k)) for n,k in [('삼각형',dict(en='tl',ex='ts')),('점수4',dict(en='b',ex='s')),('[숏]삼각형',dict(en='ts',ex='tl',side=-1))]];show(L)
        for k in('QQQ','SPY'):
            if k in D:show([dict(k=k,**line('삼각형',pool({k:D[k]}))),dict(k=k,**line('점수4',pool({k:D[k]},en='b',ex='s')))])
    else:
        ks=list(D) if w!='us' else list(D)
        for k in ks:extra(*D[k])
        def g(K):
            Q={k:D[k] for k in K};L=[]
            for e,nm in(('div','RSI 상승 다이버전스'),('ob','오더블록 되돌림'),('fib','피보 0.618 닿음')):
                for hd in(5,20):L.append(line(f'{nm} {hd}봉',pool(Q,en=e,ex=None,hold=hd)))
            R=[]
            for t in K:
                A,I=D[t];z=run(A,I,en='ob',ex=None,slp=I['obsl'],tp=2.,ok=A.get('ok'))
                if len(z):z['tk']=t;z['t']=A['t'][z.e.values];z['b']=base(A,z,1);R.append(z)
            L.append(line('오더블록 되돌림 상자밑 손절 1:2',pd.concat(R)));show(L)
        if w=='us':g(ks)
        else:
            for k in ks:
                if k in('QQQ','SPY','BTCUSDT','ETHUSDT'):print('==',k);g([k])
