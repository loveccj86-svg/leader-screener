# 도지 매수 vs 닿자마자 매수 vs 근처 아무 날 vs 20월선 돌파 vs 단계별
from dj import *; import warnings; warnings.filterwarnings('ignore')
E=pickle.load(open('dj_e.pkl','rb')); rng=np.random.default_rng(3); pf=lambda v:v[v>0].sum()/max(-v[v<=0].sum(),1e-9)
def dead(c): return G[c]['ix'][-1]<LAST-pd.Timedelta(days=10)
# --- 1) 같은 구역 안에서 도지 날과 도지 아닌 날의 이후 수익 (사건 안 평균끼리 비교)
def zone():
    print('■ 구역(선 −7~+7%) 안 날들의 이후 수익: 신호일 − 같은 사건의 다른 날')
    SIG=dict(도지10='dj',도지20='dj20',망치='ham')
    for nm,k in SIG.items():
        for h in(5,20,60,120,250):
            df=[];a=[];b=[];w=[]
            for e in E:
                x=G[e['c']]; N=e['near']; N=N[N+h<len(x['c'])]
                if len(N)<3: continue
                s=x[k][N]; r=x['c'][N+h]/x['c'][N]-1
                if s.any() and (~s).any(): a.append(r[s].mean()); b.append(r[~s].mean()); w.append((r[s]>0).mean())
            a,b=np.array(a),np.array(b); d=a-b; bs=rng.choice(d,(3000,len(d))).mean(1); print(f'{nm} {h}일: 신호 {a.mean():+.1%} 다른날 {b.mean():+.1%} 차이 {d.mean():+.2%} 90%[{np.quantile(bs,.05):+.2%},{np.quantile(bs,.95):+.2%}] n={len(d)}')
# --- 2) 매매. 청산: S=신호일 저점 종가 이탈, L=선 −7% 종가 이탈, 둘 중 먼저(SL), H=보유, 목표 없음 / 20월선 종가 이탈
def ma20(c):
    m=M[c].Close; a=m.ewm(span=20,adjust=False).mean().where(np.arange(len(m))>=19); return m,a
MA={c:ma20(c) for c in D}
XS={c:np.flatnonzero(((m>a)&(m.shift()<=a.shift())).values) for c,(m,a) in MA.items()}
def brk(c,k,wmax=24):   # k일 뒤 24개월 안 첫 20월선 월 종가 돌파 → (월번호, 월말 일봉 번호)
    m,a=MA[c]; j=m.index.searchsorted(G[c]['ix'][k]); z=XS[c][XS[c]>=j]
    if len(z) and z[0]-j<=wmax and z[0]<len(m)-1: return int(z[0]),int(G[c]['ix'].searchsorted(m.index[z[0]],side='right'))-1
    return None
def first(c,k,cond,n=None):
    q=np.flatnonzero(cond[k+1:]) ; return k+1+q[0] if len(q) else None
def pos(c,k,stop=None,ln=None,upto=None,ma=False,intr=False):   # 종가 매수 k → (청산번호,수익,이유)
    x=G[c]; cl=x['c']; n=len(cl); end=(n-1,'상폐' if dead(c) else '보유'); c1=[]
    if stop is not None:
        if intr:
            q=first(c,k,x['l']<stop)
            if q: c1.append((q,'손절',min(stop,x['o'][q])))
        else:
            q=first(c,k,cl<stop)
            if q: c1.append((q,'손절',cl[q]))
    if ln is not None:
        L=line(ln,np.arange(k+1,n)); q=np.flatnonzero(cl[k+1:]<L*.93)
        if len(q): c1.append((k+1+q[0],'선이탈',cl[k+1+q[0]]))
    if ma:
        m,a=MA[c]; j=m.index.searchsorted(x['ix'][k]); z=[u for u in range(j+1,len(m)) if m.iloc[u]<a.iloc[u] and m.iloc[u-1]>=a.iloc[u-1]]
        if z: q=int(x['ix'].searchsorted(m.index[z[0]],side='right'))-1; c1.append((max(q,k+1),'20월선',cl[max(q,k+1)] if q>k else cl[k]))
    t=min(c1) if c1 else (end[0],end[1],cl[-1]); return t[0],t[2]/cl[k]*(1-FEE)-1,t[1]
def fs(e,key): N=e['near']; s=N[G[e['c']][key][N]]; return int(s[0]) if len(s) else None
def st(R,nm):
    r=np.array([q['r'] for q in R]); y=np.array([q['y'] for q in R]); s=np.sort(r)[::-1]; g,l=r[r>0],r[r<=0]
    print(f"{nm:<26} {len(r):>5}건 승{(r>0).mean():.0%} 손익비{g.mean()/-l.mean():.1f} PF{pf(r):.2f} 2건뺀{pf(s[2:]):.2f} 10%뺀{pf(s[int(len(s)*.1):]):.2f} 평균{r.mean():+.1%} 중앙{np.median(r):+.1%} 보유{y.mean():.1f}년 최악{r.min():.0%} −30%↓{(r<-.3).mean():.1%} −50%↓{(r<-.5).mean():.1%}")
def run(pick,ex):   # 한 종목 한 자리
    R=[]; busy={}
    for e in sorted(E,key=lambda e:e['d']):
        k=pick(e); c=e['c']
        if k is None or k>=len(G[c]['c'])-1 or k<=busy.get(c,-1): continue
        q,r,w=ex(e,k); busy[c]=q; R.append(dict(e=e,c=c,n=e['n'],ne=e['ne'],k=k,q=q,d=G[c]['ix'][k],r=r,w=w,y=max((q-k)/244,.01)))
    return R
def rand(e):
    N=e['near']; return int(rng.choice(N)) if len(N) else None
pk={'닿자마자':lambda e:e['k'],'첫 도지10':lambda e:fs(e,'dj'),'첫 도지20':lambda e:fs(e,'dj20'),'첫 망치':lambda e:fs(e,'ham'),'구역 아무 날':rand}
ex={'그 날 저점 종가 이탈':lambda e,k:pos(e['c'],k,stop=G[e['c']]['l'][k]),'선 −7% 종가 이탈':lambda e,k:pos(e['c'],k,ln=e),'저점 또는 선':lambda e,k:pos(e['c'],k,stop=G[e['c']]['l'][k],ln=e),'보유만':lambda e,k:pos(e['c'],k)}
if __name__=='__main__':
    zone()
    OUT={}
    for xn,xf in ex.items():
        print('■ 매도:',xn)
        for pn,pfn in pk.items(): R=run(pfn,xf); OUT[pn,xn]=R; st(R,pn)
    pickle.dump(OUT,open('dj_o.pkl','wb'))
