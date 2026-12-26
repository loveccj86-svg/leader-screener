# 트레이딩뷰 'All-in-One Chart Structure' (Friendly_IT, MPL 2.0) 신호를 코드 그대로 옮긴 엔진
import numpy as np, pandas as pd, glob, warnings; warnings.filterwarnings('ignore')
from numba import njit
R='/home/user/leader-screener/backtest/'; COST=.0023
def ema(x,n): return pd.Series(x).ewm(span=n,adjust=False).mean().values
@njit(cache=True)
def rma(x,n):
    r=np.full(len(x),np.nan); s=0.;k=0
    for i in range(len(x)):
        if np.isnan(x[i]): continue
        k+=1
        if k<n: s+=x[i]
        elif k==n: s+=x[i]; r[i]=s/n
        else: r[i]=(r[i-1]*(n-1)+x[i])/n
    return r
@njit(cache=True)
def state(rl,rs,isb,iss,bsc,ssc,o,h,l,c,v,va):
    n=len(rl); tl=np.zeros(n,np.bool_);ts=tl.copy();b=tl.copy();s=tl.copy(); st=0;lb=-100;ls=-100
    for i in range(n):
        if rl[i] and not rs[i] and st!=1: st=1;tl[i]=True
        elif rs[i] and not rl[i] and st!=-1: st=-1;ts[i]=True
        if i and isb[i] and not isb[i-1] and i-lb>=10: b[i]=True;lb=i
        if i and iss[i] and not iss[i-1] and i-ls>=10: s[i]=True;ls=i
    return tl,ts,b,s
def ind(o,h,l,c,v):
    n=len(c);S=pd.Series(c);pc=np.r_[np.nan,c[:-1]]
    f,s=ema(c,7),ema(c,20);va=pd.Series(v).rolling(20).mean().values
    m=S.rolling(20).mean().values;d=2*S.rolling(20).std(ddof=0).values
    w=2*d;bb=np.where(w>0,(c-(m-d))/np.where(w>0,w,1)*100,50.);bb[np.isnan(m)]=np.nan
    ch=c-pc;u=rma(np.maximum(ch,0),14);dn=rma(np.maximum(-ch,0),14);rsi=np.where(dn==0,100.,100-100/(1+u/np.where(dn==0,1,dn)));rsi[np.isnan(u)]=np.nan
    up=np.r_[np.nan,h[1:]-h[:-1]];lo=np.r_[np.nan,l[:-1]-l[1:]]
    pdm=np.where(np.isnan(up),np.nan,np.where((up>lo)&(up>0),up,0));mdm=np.where(np.isnan(lo),np.nan,np.where((lo>up)&(lo>0),lo,0))
    tr=np.where(np.isnan(pc),h-l,np.maximum(h-l,np.maximum(abs(h-pc),abs(l-pc))));atr=rma(tr,14)
    p=100*rma(pdm,14)/atr;q=100*rma(mdm,14)/atr;t=p+q;adx=100*rma(np.abs(p-q)/np.where(t==0,1,t),14)
    ml=ema(c,12)-ema(c,26);sg=ema(ml,9);dob=np.sign(np.nan_to_num(ch))*v
    huge=v>va*1.8;vok=v>va*1.2
    eu=((c>s)&huge)|((c>o)&vok&((bb<35)|(rsi<42)));ed=((c<s)&huge)|((c<o)&vok&((bb>65)|(rsi>58)))
    ok=~(adx<20)|huge|(bb<30)|(bb>70)
    rl=((f>s)|eu)&ok&vok;rs=((f<s)|ed)&ok&vok
    bs=rl*2+(ml>sg)*1+(rsi<65)*1+(dob>0)*1+(bb<45)*1;ss=rs*2+(ml<sg)*1+(rsi>50)*1+(dob<0)*1+(bb>65)*1
    tl,ts,b,x=state(rl,rs,(bs>=4)&~rs&vok,(ss>=4)&~rl&vok,bs,ss,o,h,l,c,v,va)
    W=60
    for a in(tl,ts,b,x):a[:W]=False
    return dict(tl=tl,ts=ts,b=b,s=x,sb=b&(bs>=5),ss=x&(ss>=5),bs=bs,ssc=ss,e7=f,e20=s,m=m,bu=m+d,bl=m-d,rsi=rsi,adx=adx,atr=atr,va=va,rv=v/va,bb=bb,rl=rl,rs=rs)
@njit(cache=True)
def trades(o,h,l,c,en,ex,ok,side,stop,slp,tpR,hold):
    """신호 봉 종가 확인 → 다음 봉 시가 진입, 반대 신호 다음 봉 시가 청산. stop: 진입가 대비 고정 손절(0=없음)
    slp: 봉별 손절 가격(nan=없음), tpR: 손절폭의 몇 배에서 익절(0=없음), hold: 최대 보유 봉(0=없음). 한 봉에서 겹치면 손절 우선"""
    n=len(c);R=[];i=0
    while i<n-1:
        if not(en[i] and ok[i]): i+=1;continue
        e=i+1;p=o[e];st=np.nan
        if stop>0: st=p*(1-side*stop)
        if not np.isnan(slp[i]): st=slp[i]
        if not np.isnan(st) and (p-st)*side<=0: i+=1;continue
        tp=p+tpR*(p-st) if tpR>0 else np.nan
        mae=0.;mfe=0.;k=e;r=np.nan;why=0
        while k<n:
            if k>e and (ex[k-1] or (hold>0 and k-e>=hold)):
                r=side*(o[k]/p-1);why=1;break
            if not np.isnan(st) and ((side==1 and l[k]<=st) or (side==-1 and h[k]>=st)):
                q=min(o[k],st) if side==1 else max(o[k],st);r=side*(q/p-1);why=3;mae=min(mae,r);break
            if not np.isnan(tp) and ((side==1 and h[k]>=tp) or (side==-1 and l[k]<=tp)):
                q=max(o[k],tp) if side==1 else min(o[k],tp);r=side*(q/p-1);why=2;break
            mae=min(mae,side*((l[k] if side==1 else h[k])/p-1));mfe=max(mfe,side*((h[k] if side==1 else l[k])/p-1));k+=1
        if why==0:k=n-1;r=side*(c[k]/p-1)
        R.append((i,e,k,p,r-.0023,mae,mfe,float(why)))
        i=max(k-1,i+1) if why==1 else max(k,i+1)
    return R
CO=['i','e','x','ep','r','mae','mfe','why']
def run(A,I,en='tl',ex='ts',side=1,stop=0.,slp=None,tp=0.,hold=0,ok=None):
    n=len(A['c']);z=trades(A['o'],A['h'],A['l'],A['c'],I[en],I[ex] if ex else np.zeros(n,bool),np.ones(n,bool) if ok is None else ok,side,stop,np.full(n,np.nan) if slp is None else slp,tp,hold)
    return pd.DataFrame(z,columns=CO).astype({'i':int,'e':int,'x':int,'why':int})
def arr(d,cols='ohlcv'):
    o,h,l,c,v=[d[k].values.astype(float) for k in cols];o=np.where(o>0,o,c);l=np.where(l>0,l,c);h=np.maximum(np.maximum(h,c),o);l=np.minimum(np.minimum(l,c),o)
    return dict(o=o,h=h,l=l,c=c,v=np.nan_to_num(v),t=d.t.values)
def etf():
    d=pd.read_parquet(R+'results_tv/etf_d.parquet');return {k:arr(g[g.t<'2026-12-25']) for k,g in d.groupby('tk')}
def crypto():
    d=pd.read_parquet(R+'results_tv/crypto_4h.parquet');return {k:arr(g) for k,g in d.groupby('tk')}
def idx():
    d=pd.read_csv(R+'results_idx/idx_daily.csv',parse_dates=['date']);O={}
    for k,s in(('^IXIC','1985-01-01'),('^GSPC','1962-01-01'),('^KS11','2001-01-01'),('^KQ11','2001-01-01')):
        g=d[(d.tk==k)&(d.date>=s)&(d.Close>0)&(d.Volume>0)].drop_duplicates('date',keep='last').sort_values('date').rename(columns=dict(date='t',Open='o',High='h',Low='l',Close='c',Volume='v'));O[k]=arr(g)
    return O
RN=dict(Open='o',High='h',Low='l',Close='c',Volume='v')
def us():
    d=pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(R+'results_band/d_*.parquet'))]).rename(columns=RN);d['tk']=d.tk.astype(str);d=d[(d.c>0)&~d.tk.isin(['CPWR','EP','PARA'])].sort_values(['tk','t'])
    H=pd.read_csv(R+'results_band/sp500_hist.csv',parse_dates=['date']);hd=H.date.values;sets=[set(x.split(',')) for x in H.tickers];O={}
    for k,g in d.groupby('tk'):
        g=g.drop_duplicates('t',keep='last')
        if len(g)<300:continue
        A=arr(g);j=np.searchsorted(hd,A['t'],'right')-1;mm=np.array([k in s or k.replace('-','.') in s for s in sets]);A['mem']=mm[np.maximum(j,0)]
        if A['mem'].any():
            A['ok']=A['mem']&(pd.Series(A['c']*A['v']).rolling(20).mean().values>2e7);O[k]=A
    return O
def kr():
    d=pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(R+'results_b4/pxL_*.parquet'))]).rename(columns=dict(date='t'));d=d[d.c>0].sort_values(['code','t']);O={}
    for k,g in d.groupby('code'):
        g=g.drop_duplicates('t',keep='last')
        if len(g)<300:continue
        A=arr(g);bad=np.r_[False,abs(A['c'][1:]/A['c'][:-1]-1)>.32];nb=pd.Series(bad[::-1]).rolling(60,min_periods=1).max().values[::-1]>0
        A['ok']=(pd.Series(A['c']*A['v']).rolling(20).mean().values>5e9)&~nb&(A['v']>0);O[k]=A
    return O
def hourly():
    d=pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(R+'results_band/h_*.parquet')+glob.glob(R+'results_band/hx_*.parquet'))]).rename(columns=RN);d['tk']=d.tk.astype(str)
    return {k:arr(g.drop_duplicates('t',keep='last').sort_values('t')) for k,g in d.groupby('tk') if len(g)>500}
def st(r):
    r=np.asarray(r,float);n=len(r)
    if n==0:return dict(n=0)
    w,l=r[r>0],r[r<=0];s=np.sort(r)[::-1];pf=lambda a:a[a>0].sum()/max(-a[a<=0].sum(),1e-12)
    return dict(n=n,win=round(len(w)/n*100,1),rr=round(w.mean()/-l.mean(),2) if len(w) and len(l) else np.nan,pf=round(pf(r),2),exp=round(r.mean()*100,2),med=round(np.median(r)*100,2),pf2=round(pf(s[2:]),2) if n>2 else np.nan,exp2=round(s[2:].mean()*100,2) if n>2 else np.nan,top10=round(s[:max(1,int(np.ceil(n*.1)))].clip(min=0).sum()/max(w.sum(),1e-12)*100),best=round(s[0]*100,1),worst=round(s[-1]*100,1))
def show(rows): print(pd.DataFrame(rows).to_string(index=False),flush=True)
