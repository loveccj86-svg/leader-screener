# 추세선에 닿은 뒤 일봉 도지에서 사는 전략 (국내). 신호·청산 계산
import pickle,sys,numpy as np,pandas as pd
D=pickle.load(open('kr_d.pkl','rb')); W,M,NM=pickle.load(open('kr.pkl','rb')); T=pd.read_pickle('kr_t.pkl').sort_values('w'); FEE=.0023; LAST=pd.Timestamp('2026-12-22')
BODY=.10; RNG=.02; WIN=120     # 도지: |종가−시가| ≤ 고저폭의 10%, 고저폭 ≥ 종가의 2%. 닿은 뒤 120거래일 안
def prep():
    G={}
    for c,d in D.items():
        o,h,l,cl=[d[k].values.astype(float) for k in('Open','High','Low','Close')]; rg=h-l; pc=np.r_[np.nan,cl[:-1]]
        body=np.abs(cl-o)/np.where(rg>0,rg,np.nan); ok=(rg/cl>=RNG)
        dj=(body<=BODY)&ok; dj20=(body<=.2)&ok; lw=(np.minimum(o,cl)-l)/np.where(rg>0,rg,np.nan)
        mn20=pd.Series(l).rolling(20).min().values
        G[c]=dict(ix=d.index,o=o,h=h,l=l,c=cl,dj=dj,dj20=dj20,ham=(lw>=.6)&(body<=.3)&ok,lw=lw,low20=l<=mn20*1.0001,ok=ok)
    return G
G=prep()
# 닿은 사건: 같은 종목에서 120거래일 안에 다시 닿은 것은 하나로. 닿음 3번↑ 선 우선
def events():
    E=[]
    for c,g in T.groupby('c'):
        x=G[c]; wd=W[c].index; last=-10**9
        for t,q in g.sort_values(['w','ne'],ascending=[True,False]).groupby('w',sort=True):
            q=q.iloc[0]; k0=int(x['ix'].searchsorted(t-pd.Timedelta(days=6))); k1=int(x['ix'].searchsorted(t,side='right'))
            ln=lambda k:np.exp(q.b+q.s*((wd.searchsorted(x['ix'][k])) - q.i))
            f=[k for k in range(k0,k1) if x['l'][k]<=ln(k)*1.07 and x['c'][k]>=ln(k)*.93]
            if not f: continue
            k=f[0]
            if k-last<WIN: continue
            last=k; kk=np.arange(k,min(k+WIN,len(x['c']))); L=np.exp(q.b+q.s*(wd.searchsorted(x['ix'][kk])-q.i)); near=(x['l'][kk]<=L*1.07)&(x['c'][kk]>=L*.93)
            E.append(dict(c=c,n=NM[c],k=k,d=x['ix'][k],ne=int(q['ne']),i=int(q.i),s=q.s,b=q.b,near=kk[near]))
    return E
def line(e,ks):
    x=G[e['c']]; wd=W[e['c']].index; return np.exp(e['b']+e['s']*(wd.searchsorted(x['ix'][ks])-e['i']))
if __name__=='__main__':
    E=events(); pickle.dump(E,open('dj_e.pkl','wb')); print('사건',len(E),'종목',len({e['c'] for e in E}))
    for nm in('dj','dj20','ham'): print(nm,'도지 나온 사건',sum(any(G[e['c']][nm][e['near']]) for e in E),'근처 날 중 비율',np.mean(np.concatenate([G[e['c']][nm][e['near']] for e in E])).round(3))
    print('연도',pd.Series([e['d'].year for e in E]).value_counts().sort_index().to_dict())
    # 1) 닿은 뒤 그냥 두면
    R=[]
    for e in E:
        x=G[e['c']]; k=e['k']; cl=x['c']; n=len(cl); r={}
        for y in(1,2,3,5):
            j=k+int(244*y); dead=x['ix'][-1]<LAST-pd.Timedelta(days=10)
            r[f'r{y}']=cl[j]/cl[k]-1 if j<n else (cl[-1]/cl[k]-1 if dead else np.nan); seg=cl[k:min(j,n-1)+1]; r[f'm{y}']=seg.min()/cl[k]-1 if j<n or dead else np.nan
        kk=np.arange(k,min(k+732,n)); Z=cl[kk]/line(e,kk); b=np.flatnonzero(Z<.9); r['brk']=len(b)>0; r['bk']=k+b[0] if len(b) else -1; r['full3']=k+732<n or dead
        if len(b):
            q=k+b[0]; j=q+732; r['br']=cl[q]/cl[k]-1; r['a3']=cl[j]/cl[q]-1 if j<n else (cl[-1]/cl[q]-1 if dead else np.nan); r['am3']=cl[q:min(j,n-1)+1].min()/cl[q]-1
        R.append(dict(c=e['c'],n=e['n'],d=e['d'],ne=e['ne'],**r))
    R=pd.DataFrame(R); R.to_pickle('dj_f.pkl'); 
    for y in(1,2,3,5):
        r=R[f'r{y}'].dropna(); m=R[f'm{y}'].dropna(); print(f'{y}년 뒤 {len(r)}건: 중앙 {r.median():+.0%} 평균 {r.mean():+.0%} 손실 {(r<0).mean():.0%} −30%↓ {(r<-.3).mean():.0%} −50%↓ {(r<-.5).mean():.0%} | 도중 최저 중앙 {m.median():.0%} −50%↓ {(m<-.5).mean():.0%}')
    Q=R[R.full3]; print('3년 안 선 −10% 종가 이탈',Q.brk.mean().round(3),len(Q)); 
    for b,g in Q.groupby('brk'): print(' 이탈' if b else ' 유지',len(g),f'3년 뒤 중앙 {g.r3.median():+.0%} 평균 {g.r3.mean():+.0%} −50%↓ {(g.r3<-.5).mean():.0%} 도중 −50%↓ {(g.m3<-.5).mean():.0%}')
    g=Q[Q.brk]; print('이탈일까지 손실 중앙',g.br.median().round(3),'이탈 뒤 3년: 중앙',g.a3.median().round(3),'더 하락',(g.a3<0).mean().round(2),'도중 추가 −30%↓',(g.am3<-.3).mean().round(2),'−50%↓',(g.am3<-.5).mean().round(2))
