# 밴드매매 백테스트 공통: 데이터, 지표, 신호(에피소드), 청산 시뮬
import glob, numpy as np, pandas as pd
from numba import njit
R='/home/user/leader-screener/backtest/results_band/'
COST=0.0023
ETFS=set("SPY QQQ SOXX SMH SOXL SOXS TQQQ SQQQ QLD TSLL IWM DIA XLF XLE XLK XLV KRE HYG SCHD RSP GDX VOO".split())
def raw(k):
    a=pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(R+k+'_*.parquet')+glob.glob(R+k+'x_*.parquet'))]);a['tk']=a.tk.astype(str)
    a=a[(a.Close>0)&(a.Low>0)&(a.Open>0)].sort_values(['tk','t'],kind='stable').drop_duplicates(['tk','t'])
    return a
@njit(cache=True)
def rsi(c,n):
    r=np.full(len(c),np.nan)
    if len(c)<=n:return r
    u=0.;d=0.
    for i in range(1,n+1):
        x=c[i]-c[i-1];u+=max(x,0);d+=max(-x,0)
    u/=n;d/=n;r[n]=100-100/(1+u/d) if d>0 else 100
    for i in range(n+1,len(c)):
        x=c[i]-c[i-1];u=(u*(n-1)+max(x,0))/n;d=(d*(n-1)+max(-x,0))/n
        r[i]=100-100/(1+u/d) if d>0 else 100
    return r
@njit(cache=True)
def mfi(h,l,c,v,n):
    m=len(c);r=np.full(m,np.nan);tp=(h+l+c)/3;p=np.zeros(m);q=np.zeros(m)
    for i in range(1,m):
        if tp[i]>tp[i-1]:p[i]=tp[i]*v[i]
        elif tp[i]<tp[i-1]:q[i]=tp[i]*v[i]
    for i in range(n,m):
        a=p[i-n+1:i+1].sum();b=q[i-n+1:i+1].sum()
        if a+b>0:r[i]=100*a/(a+b)
    return r
def sma(x,n):
    s=pd.Series(x);return s.rolling(n).mean().values
def std0(x,n):return pd.Series(x).rolling(n).std(ddof=0).values
def lag(x):
    y=np.empty(len(x));y[0]=np.nan;y[1:]=x[:-1];return y
def bands(c):
    m=sma(c,20);s=std0(c,20);return m,m-2*s,m+2*s,m*.9,m*1.1

# --- 청산: 60분봉(또는 일봉) 단위로 순서대로 확인. 같은 봉에서 손절·익절 겹치면 손절 우선
@njit(cache=True)
def sim(o,h,l,c,i0,ep,stop,tgt,tgt2,frac,xsig,maxb,trail_be):
    """i0봉 시가 ep에 매수. stop=손절폭(0이면 없음). tgt[i]=1차 목표가(전날 값, nan 가능)에 frac 매도, tgt2[i]=나머지 목표.
    xsig[i]=1이면 그 봉 종가 확인 뒤 다음 봉 시가 전량 매도. 반환: 수익률, 끝난 봉, 이유, 최대평가손, 최대평가익, 최저까지봉"""
    n=len(c);sp=ep*(1-stop) if stop>0 else 0.;rem=1.;ret=0.;mae=0.;mfe=0.;half=False
    for i in range(i0,n):
        if i>i0 and xsig[i-1]==1:
            ret+=rem*(o[i]/ep-1);return ret,i,3,mae,mfe
        if sp>0 and l[i]<=sp:
            px=min(o[i],sp) if i>i0 else sp
            ret+=rem*(px/ep-1);mae=min(mae,px/ep-1);return ret,i,(1 if not half else 5),mae,mfe
        mae=min(mae,l[i]/ep-1);mfe=max(mfe,h[i]/ep-1)
        if i>i0:
            if (not half) and tgt[i]==tgt[i] and h[i]>=tgt[i]:
                px=max(o[i],tgt[i]);ret+=frac*(px/ep-1);rem-=frac;half=True
                if rem<1e-9:return ret,i,2,mae,mfe
                if trail_be and px>ep:sp=max(sp,ep)
            if half and rem>1e-9 and tgt2[i]==tgt2[i] and h[i]>=tgt2[i]:
                ret+=rem*(max(o[i],tgt2[i])/ep-1);return ret,i,2,mae,mfe
        if i-i0>=maxb:
            ret+=rem*(c[i]/ep-1);return ret,i,4,mae,mfe
    return ret+rem*(c[n-1]/ep-1),n-1,0,mae,mfe

def st(r):
    r=np.asarray(r,float);r=r[~np.isnan(r)];n=len(r)
    if n==0:return dict(n=0)
    w=r[r>0];l=r[r<=0];s=np.sort(r)[::-1];pf=lambda x:x[x>0].sum()/max(1e-12,-x[x<=0].sum())
    return dict(n=n,win=len(w)/n*100,rr=(w.mean()/-l.mean()) if len(w) and len(l) else np.nan,pf=pf(r),exp=r.mean()*100,med=np.median(r)*100,pf2=pf(s[2:]) if n>2 else np.nan,top10=s[:max(1,int(np.ceil(n*.1)))].clip(0).sum()/max(1e-12,w.sum())*100)
def show(rows):print(pd.DataFrame(rows).round(2).to_string(index=False),flush=True)
