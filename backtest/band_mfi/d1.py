# 일봉 대용(2010~2026): 240분봉 RSI14·MFI14 ≈ 일봉 RSI7·MFI7, 240분 20선 ≈ 일봉 10일선. 그날 S&P500 구성 종목만
import pickle,re
from core import *
EX=['m10','mid','up','half','third','d5','d20'];ST=[0,.03,.05,.08,.12,.2]
def member():
    d=pd.read_csv(R+'sp500_hist.csv',parse_dates=['date']).sort_values('date');out={}
    for a,s in zip(d.date,d.tickers):
        for k in set(re.sub(r'-\d{6}$','',x).replace('.','-') for x in s.split(',')):out.setdefault(k,[]).append(a)
    ds=d.date.values;ix={x:i for i,x in enumerate(ds)};M={}
    for k,v in out.items():
        a=np.zeros(len(ds)+0,bool);a[[ix[np.datetime64(x)] for x in v]]=True;M[k]=a
    return ds,M
def prep():
    A=raw('d');ds,M=member();out={}
    for tk,g in A.groupby('tk',sort=True):
        if len(g)<300:continue
        p={k:g[n].values.astype(float) for k,n in zip('ohlcv',('Open','High','Low','Close','Volume'))};p['h']=np.maximum.reduce([p['h'],p['o'],p['c']]);p['l']=np.minimum.reduce([p['l'],p['o'],p['c']])
        p['t']=g.t.values.astype('datetime64[D]');c=p['c'];p['m'],p['bl'],p['bu'],p['el'],p['eu']=bands(c)
        p['rsi']=rsi(c,7);p['mfi']=mfi(p['h'],p['l'],c,p['v'],7);p['rsi14']=rsi(c,14);p['mfi14']=mfi(p['h'],p['l'],c,p['v'],14)
        for n in(10,60,200,244):p[f's{n}']=sma(c,n)
        p['dv']=lag(sma(c*p['v'],20));i=np.clip(np.searchsorted(ds,p['t'].astype('datetime64[ns]'),'right')-1,0,None)
        p['mem']=M[tk][i] if tk in M else np.zeros(len(c),bool);p['tk']=tk
        j=np.abs(c[1:]/c[:-1]-1);p['jump']=np.r_[0,j];p['nan']=np.full(len(c),np.nan);p['x0']=np.zeros(len(c),dtype=np.int64);p['ab']=c>p['s10']
        p['tm']=lag(p['m']);p['tu']=lag(p['bu']);out[tk]=p
    return out
def xs10(p,i):
    x=np.zeros(len(p['c']),dtype=np.int64);a=np.flatnonzero(p['ab'][i+1:i+90])
    if len(a):
        s=i+1+a[0];b=np.flatnonzero(~p['ab'][s+1:s+120])
        if len(b):x[s+1+b[0]]=1
    return x
def run(p,i,stop,ex,maxb=60,i0=None,ep=None):
    i0=i+1 if i0 is None else i0;ep=p['o'][i0] if ep is None else ep
    e=min(len(p['c']),i0+maxb+3);sl=slice(max(0,i0-1),e);q=i0-sl.start
    X=xs10(p,i)[sl] if ex=='m10' else p['x0'][sl];N=p['nan'][sl];tm,tu=p['tm'][sl],p['tu'][sl]
    t1,t2,f,be=dict(m10=(N,N,1.,0),mid=(tm,N,1.,0),up=(tu,N,1.,0),half=(tm,tu,.5,0),halfbe=(tm,tu,.5,1),third=(tm,tu,1/3,0)).get(ex,(N,N,1.,0))
    z=sim(p['o'][sl],p['h'][sl],p['l'][sl],p['c'][sl],q,ep,stop,t1,t2,f,X,int(ex[1:])-1 if ex in('d5','d20') else maxb,bool(be))
    return z[0],z[1]+sl.start,z[2] if z[2] or e<len(p['c']) else 0,z[3],z[4]
def events(p,RT=30.,MT=10.,start='2010-01-01'):
    n=len(p['c']);ev=[];on=False;got=set();lo=lag(np.fmax(p['bl'],p['el']));s=max(30,int(np.searchsorted(p['t'],np.datetime64(start))));i0=s
    for i in range(s,n-1):
        if on and p['c'][i-1]>=p['m'][i-1]:on=False
        r,m=p['rsi'][i],p['mfi'][i]
        if not on and p['l'][i]<=lo[i]:on=True;got={'T'};i0=i;ev.append(('T',i,i0))
        if on:
            for k,ok in(('R',r<=RT),('RM',r<RT and m<MT),('XM',r>=RT and m<MT),('M',m<MT)):
                if ok and k not in got:got.add(k);ev.append((k,i,i0))
        elif r<RT and m<MT and not(ev and ev[-1][0]=='NB' and i-ev[-1][1]<10):ev.append(('NB',i,i))
    return ev
if __name__=='__main__':
    P=prep();pickle.dump(P,open('/home/user/band/d.pkl','wb'),4);print(len(P))
    c={k:pd.Series(p['c'],index=p['t']) for k,p in P.items() if k not in ETFS and k not in('CPWR','EP','PARA')};m={k:pd.Series(p['mem'],index=p['t']) for k,p in P.items() if k not in ETFS and k not in('CPWR','EP','PARA')}
    C=pd.DataFrame(c);M=pd.DataFrame(m).fillna(False).astype(bool);r=C.pct_change(fill_method=None).where(M.shift(1,fill_value=False)).clip(-.6,.6).mean(axis=1).fillna(0)
    [C.pop(k) for k in()];ix=(1+r).cumprod();ix.to_pickle('/home/user/band/ix.pkl');print('구성종목 중 데이터 있는 비율',(M.sum(axis=1)/500)[['2010-06-01','2015-06-01','2020-06-01','2025-06-02']].round(2).to_dict())
