# 최종 비교: 투입 자금 1년당 수익, 코스피 대비 초과, 물타기, 제외 조건
from dj3 import *
I=pd.read_csv('idx.csv',parse_dates=['date']); KS=I[I.tk=='^KS11'].set_index('date').Close.sort_index()
FX=pd.read_pickle('dj_x.pkl'); FX=FX.loc[:,~FX.columns.duplicated()]; KEY={(q.c,q.d):q for q in FX.itertuples()}
def met(t):
    ix=G[t['c']]['ix']; cy=0; exk=0; h=0; pos_=[]
    for k,p,d in t['L']:
        if d>0: pos_.append((k,d))
    q=t['q']; cy=sum(d*max((q-k)/244,1/244) for k,d in pos_)
    # 첫 매수가 중간에 정리되는 단계별은 실제 보유 구간으로
    if any(d<0 for _,_,d in t['L'][:-1]):
        j=[i for i,(k,p,d) in enumerate(t['L']) if d<0][0]; kq=t['L'][j][0]; cy=sum(d*max((kq-k)/244,1/244) for k,p,d in t['L'][:j] if d>0)+sum(d*max((q-k)/244,1/244) for k,p,d in t['L'][j+1:] if d>0)
    a=0
    L=t['L']; cur=[]
    for k,p,d in L:
        if d>0: cur.append((k,d))
        else:
            for kk,dd in cur: a+=dd*(KS.asof(ix[k])/KS.asof(ix[kk])-1)
            cur=[]
    return cy,t['r']-a
def rep(R,nm):
    r=np.array([t['r'] for t in R]); z=np.array([met(t) for t in R]); ym=np.array([str(t['d'])[:7] for t in R]); u,iv=np.unique(ym,return_inverse=True); sx=np.bincount(iv,z[:,1]); cn=np.bincount(iv); sr=np.bincount(iv,r); sc=np.bincount(iv,z[:,0]); b=rng.integers(0,len(u),(4000,len(u))); X=sx[b].sum(1)/cn[b].sum(1); A=sr[b].sum(1)/sc[b].sum(1)
    h=np.array([t['d']<pd.Timestamp('2015-07-01') for t in R]); s=np.sort(r)[::-1]; g,l=r[r>0],r[r<=0]
    print(f"{nm:<24}{len(r):>5} 승{(r>0).mean():.0%} 손익{g.mean()/-l.mean():.1f} PF{pf(r):.2f}/{pf(s[2:]):.2f}/{pf(s[int(len(s)*.1):]):.2f} 평균{r.mean():+.1%} 중앙{np.median(r):+.1%} | 투입1년당 {r.sum()/z[:,0].sum():+.1%}[{np.quantile(A,.05):+.1%},{np.quantile(A,.95):+.1%}] | 코스피초과 {z[:,1].mean():+.1%}[{np.quantile(X,.05):+.1%},{np.quantile(X,.95):+.1%}] | −30%↓{(r<-.3).mean():.1%} −50%↓{(r<-.5).mean():.1%} 최악{r.min():.0%} | PF전/후 {pf(r[h]):.2f}/{pf(r[~h]):.2f}",flush=True)
def avgdown(e,steps=(0,-.15,-.30,-.45),stop=None):   # 닿은 날 1/4, 더 빠질 때마다 1/4씩, 손절 없음
    x=G[e['c']]; k=e['k']; c=x['c']; n=len(c)
    if k>=n-1: return None
    L=[(k,c[k],.25)]; j=k
    for s in steps[1:]:
        q=np.flatnonzero(x['l'][j+1:]<=c[k]*(1+s))
        if not len(q): break
        j=j+1+q[0]; L.append((j,min(c[k]*(1+s),x['o'][j]),.25))
    j=n-1
    if L[-1][0]==n-1: L.pop()
    L.append((n-1,c[-1],-1)); return fin(e,L)
def flt(e,f): q=KEY[(e['c'],e['d'])]; return f(q)
bo=lambda e:plan(e,None,0)
def cond(f): return lambda e:bo(e) if flt(e,f) else None
def width(lo): 
    def g(e):
        t=bo(e)
        if t is None: return None
        z,kb=brk(e['c'],e['k']); return t if M[e['c']].Low.iloc[z]/t['L'][0][1]-1>=-lo else None
    return g
if __name__=='__main__':
    O=pickle.load(open('dj_p.pkl','rb'))
    for nm,R in O.items(): rep(R,nm)
    rep(full(pk['구역 아무 날'],ex['저점 또는 선']),'구역 아무날 전액·저점/선')
    rep(runp(avgdown),'물타기 4번·손절 없음')
    print('--- 20월선 돌파에 제외 조건')
    for nm,f in {'고점 −60%보다 덜 빠짐':cond(lambda q:q.고점대비>-.6),'고점 −60% 넘게 빠짐':cond(lambda q:q.고점대비<=-.6),'시총 100위 안':cond(lambda q:q.rk<=100),'시총 101~300위':cond(lambda q:q.rk>100),'코스피 200일선 아래서 닿음':cond(lambda q:not q.시장),'코스피 200일선 위에서 닿음':cond(lambda q:q.시장),'손절폭 15% 이하':width(.15),'손절폭 20% 이하':width(.20)}.items(): rep(runp(f),nm)
    # 도지 저점이 돌파 전에 깨지는 비율, 도지 뒤 최대 이익
    a=b_=c_=0; mf=[]
    for e in E:
        k=dj(e)
        if k is None or k>=len(G[e['c']]['c'])-1: continue
        q=pos(e['c'],k,stop=G[e['c']]['l'][k],ln=e); b=brk(e['c'],k); a+=1; mf.append(q[0]-k)
        if b: c_+=1; b_+=q[0]<=b[1]
    print('도지 사건',a,'돌파 나옴',c_,'돌파 전에 도지 매수 손절',b_,'손절까지 거래일 중앙',np.median(mf))
