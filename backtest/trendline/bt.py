import pickle,sys,numpy as np,pandas as pd
MK=sys.argv[1]; W,M,NM=pickle.load(open(MK+'.pkl','rb')); T=pd.read_pickle(MK+'_t.pkl'); FEE=.0023; RK=dict(kr=300,us=500)[MK]; START=pd.Timestamp(dict(kr='2004-01-01',us='1992-01-01')[MK]); LAST=max(w.index[-1] for w in list(W.values())[:400])
def ma(x,kind): return x.ewm(span=20,adjust=False).mean().where(np.arange(len(x))>=19) if kind=='ema' else x.rolling(20).mean()
def crosses(m,kind):
    c=m.Close; a=ma(c,kind); return np.flatnonzero(((c>a)&(c.shift()<=a.shift())).values),a.values
_C={}
def exits(c,mi,a,X,kind):
    if (c,mi,kind) not in _C: _C[c,mi,kind]=_ex(c,mi,a,X)
    return _C[c,mi,kind]
def _ex(c,mi,a,X):    # mi=돌파 월봉 번호. 반환: {규칙:(청산일,가격,이유)}, 최고가
    m,w=M[c],W[c]; ep=m.Close.iloc[mi]; st=m.Low.iloc[mi]; dt=m.index[mi]; k0=int(w.index.searchsorted(dt,side='right')); wo,wl,wh=w.Open.values,w.Low.values,w.High.values; mc=m.Close.values; end=(w.index[-1],w.Close.iloc[-1],'보유' if w.index[-1]>=LAST-pd.Timedelta(days=10) else '상폐'); r={'보유만':end}
    q=np.flatnonzero(wl[k0:]<st); r['저점장중']=(w.index[k0+q[0]],min(st,wo[k0+q[0]]),'손절') if len(q) else end
    j=np.arange(mi+1,len(m)); q=j[mc[j]<st]; r['저점월종가']=(m.index[q[0]],mc[q[0]],'손절') if len(q) else end
    q=j[mc[j]<a[j]]; r['20월선이탈']=(m.index[q[0]],mc[q[0]],'이탈') if len(q) else end
    # 섞은 규칙: 월 종가가 +50%(100%)를 넘기 전엔 돌파월 저점, 넘은 뒤엔 20월선 종가 이탈도 매도
    for nm,up in(('저점+50%뒤20월선',.5),('저점+100%뒤20월선',1.)):
        z=j[mc[j]>=ep*(1+up)]; q=j[(j>=z[0])&(mc[j]<a[j])] if len(z) else []; t=(m.index[q[0]],mc[q[0]],'이탈') if len(q) else end; r[nm]=t if t[0]<r['저점장중'][0] else r['저점장중']
    # 저점 이탈(장중) 또는 20월선 재돌파 때마다 손절선 올림
    cur=st; k=k0; re=[z for z in X if z>mi]; res=end
    for z in re+[None]:
        ke=len(w) if z is None else int(w.index.searchsorted(m.index[z],side='right')); q=np.flatnonzero(wl[k:ke]<cur)
        if len(q): res=(w.index[k+q[0]],min(cur,wo[k+q[0]]),'손절'); break
        if z is not None: cur=max(cur,m.Low.iloc[z])
        k=ke
    r['손절선올림']=res
    return ep,st,r,k0
def trades(kind,sel,touch=True,need=2,maxw=24):
    out=[]; G=T[T['ne']>=need].sort_values('w') if touch else None
    codes=G.c.unique() if touch else [c for c in M if (M[c].rk<=RK).any()]
    for c in codes:
        m=M[c]; X,a=crosses(m,kind)
        if not len(X): continue
        if touch:
            g=G[G.c==c]; cand={}
            for t,ne,wi,lv,i,s,b in zip(g.w,g['ne'],g.wi,g.lv,g.i,g.s,g.b):
                z=X[(X>=m.index.searchsorted(t))]
                if len(z) and z[0]-m.index.searchsorted(t)<=maxw:
                    if z[0] not in cand or ne>cand[z[0]][0]: cand[z[0]]=(ne,t,lv,i,s,b)
        else:
            cand={z:(0,m.index[z],np.nan,0,0,0) for z in X if m.index[z]>=START and z>=96 and m.rk.iloc[max(z-1,0)]<=RK}
        busy=pd.Timestamp('1900-01-01')
        for z in sorted(cand):
            if m.index[z]<=busy or z>=len(m)-1: continue
            ep,st,r,k0=exits(c,z,a,X,kind); d,p,why=r[sel]; w=W[c]; ke=int(w.index.searchsorted(d,side='right')); seg=w.iloc[k0:max(ke,k0+1)]
            out.append(dict(c=c,n=NM.get(c,c),ne=cand[z][0],touch=cand[z][1],ln=cand[z][3:],mi=z,e=m.index[z],ep=ep,st=st,risk=st/ep-1,x=d,xp=p,why=why,r=p/ep*(1-FEE)-1,mfe=seg.High.max()/ep-1 if len(seg) else 0,mae=seg.Low.min()/ep-1 if len(seg) else 0,yrs=max((d-m.index[z]).days/365.25,.02))); busy=d
    return pd.DataFrame(out)
def stat(R,full=False):
    r=R.r.values; g,l=r[r>0],r[r<=0]; s=np.sort(r)[::-1]; pf=lambda v:v[v>0].sum()/max(-v[v<=0].sum(),1e-9)
    d=dict(n=len(r),win=(r>0).mean()*100,pay=g.mean()/-l.mean() if len(l) and len(g) else np.nan,PF=pf(r),avg=r.mean()*100,med=np.median(r)*100,PF2=pf(s[2:]),PF10=pf(s[int(len(s)*.1):]),yrs=R.yrs.mean(),ann=(np.exp(np.log(np.maximum(1+r,.01)).sum()/R.yrs.sum())-1)*100,perY=r.sum()/R.yrs.sum()*100,worst=r.min()*100,open=(R.why=='보유').sum())
    return d
def cal(R):   # 달력 기준: 매달 보유 종목 같은 비중 평균 수익
    A={}
    for q in R.itertuples():
        m=M[q.c]; j1=int(m.index.searchsorted(q.x)); pv=q.ep
        for j in range(q.mi+1,min(j1,len(m)-1)+1):
            p=q.xp if j==j1 or j==len(m)-1 and q.why!='보유' and m.index[j]>=q.x else m.Close.iloc[j]
            A.setdefault(m.index[j],[]).append(p/pv-1); pv=p
    s=pd.Series({k:np.mean(v) for k,v in A.items()}).sort_index(); n=pd.Series({k:len(v) for k,v in A.items()}).sort_index(); s=s.reindex(pd.date_range(s.index[0],s.index[-1],freq='ME')).fillna(0); q=(1+s).cumprod(); return s,n,q.iloc[-1]**(12/len(q))*100-100,(q/q.cummax()-1).min()*100
def direct(need=2,cut=.90):   # 하단에 닿은 주 종가에 바로 매수, 주간 종가가 선 −10% 아래면 매도, 아니면 보유
    out=[]
    for c,g in T[T['ne']>=need].sort_values('w').groupby('c'):
        w,m=W[c],M[c]; cl=w.Close.values; busy=-1
        for wi,ne,i,s,b in zip(g.wi,g['ne'],g.i,g.s,g.b):
            if wi<=busy or wi>=len(w)-1: continue
            k=np.arange(wi+1,len(w)); q=np.flatnonzero(cl[k]<np.exp(b+s*(k-i))*cut); ke=wi+1+q[0] if len(q) else len(w)-1; busy=ke if len(q) else 10**9
            why='손절' if len(q) else ('보유' if w.index[-1]>=LAST-pd.Timedelta(days=10) else '상폐'); e=w.index[wi]; mi=min(int(m.index.searchsorted(e)),len(m)-1)
            out.append(dict(c=c,n=NM.get(c,c),ne=ne,mi=mi,e=e,ep=cl[wi],x=w.index[ke],xp=cl[ke],why=why,r=cl[ke]/cl[wi]*(1-FEE)-1,yrs=max((ke-wi)/52.18,.02)))
    return pd.DataFrame(out)
def univ():   # 그때그때 시총(거래대금) 상위 종목 전체를 같은 비중으로 매달 보유
    A={}
    for c,m in M.items():
        r=m.Close.pct_change().values; k=m.rk.shift().values<=RK; d=m.index
        for j in np.flatnonzero(k&(d>=START)&np.isfinite(r)): A.setdefault(d[j],[]).append(r[j])
    s=pd.Series({k:np.mean(v) for k,v in A.items()}).sort_index(); q=(1+s).cumprod(); return s,q.iloc[-1]**(12/len(q))*100-100,(q/q.cummax()-1).min()*100
I=pd.read_csv('idx.csv',parse_dates=['date']); 
def idx(tk,a,b): x=I[(I.tk==tk)].set_index('date').Close.resample('ME').last().loc[a:b]; r=x.pct_change().dropna(); q=(1+r).cumprod(); return q.iloc[-1]**(12/len(q))*100-100,(q/q.cummax()-1).min()*100
if __name__=='__main__':
    pd.set_option('display.width',250); rows=[]
    for kind in('ema','sma'):
        for x in('저점장중','저점월종가','20월선이탈','손절선올림','저점+50%뒤20월선','저점+100%뒤20월선','보유만'):
            for nm,kw in(('추세선2+',{}),('추세선3+',dict(need=3)),('아무 돌파',dict(touch=False))):
                R=trades(kind,x,**kw); s=stat(R); a=cal(R); rows.append(dict(ma=kind,exit=x,set=nm,**s,cagr=a[2],mdd=a[3]))
                if kind=='ema': R.to_pickle(f'{MK}_{x}_{nm}.pkl')
    for nd in(2,3): R=direct(nd); R.to_pickle(f'{MK}_바로_{nd}.pkl'); a=cal(R); rows.append(dict(ma='-',exit='바로 매수·선 −10% 이탈',set=f'추세선{nd}+',**stat(R),cagr=a[2],mdd=a[3]))
    print('같은 비중 전체',univ()[1:])
    Q=pd.DataFrame(rows); Q.to_pickle(MK+'_sum.pkl'); print(Q.round(2).to_string())
    for tk in dict(kr=['^KS11'],us=['^GSPC','^IXIC'])[MK]: print(tk,idx(tk,START+pd.DateOffset(years=0),'2026-12-31'))
    R=pd.read_pickle(f'{MK}_저점장중_추세선2+.pkl'); 0 and print(R.groupby(R.e.dt.year).r.agg(['size','mean','median']).round(2).T.to_string()); print(R.nlargest(12,'r')[['n','e','x','r','mfe','risk','why','ne']].round(2)); print(R[['risk','mfe','mae']].describe().round(2))
