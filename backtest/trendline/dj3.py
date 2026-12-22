# 단계별 매수: 계획 금액 1 기준. 매매 내역 = [(번호, 가격, 비중변화)], 달력 수익
from dj2 import *
BL={}
def bstop(c,z,kb):   # 돌파 월봉 저점 장중 이탈
    x=G[c]; s=M[c].Low.iloc[z]; q=np.flatnonzero(x['l'][kb+1:]<s)
    if len(q): j=kb+1+q[0]; return j,min(s,x['o'][j]),'손절'
    return len(x['c'])-1,x['c'][-1],('상폐' if dead(c) else '보유')
def plan(e,first_k,w,mode='b',stopk='SL'):   # w=첫 매수 비중, mode b=첫 매수가 손절돼도 돌파 때 나머지(+손절된 몫 제외) 매수, a=살아 있을 때만, f=돌파 때 전액 채움
    c=e['c']; x=G[c]; cl=x['c']; n=len(cl); L=[]; alive=0; k0=None
    k=first_k(e) if w>0 else e['k']
    if w>0:
        if k is None or k>=n-1: k=None
        else:
            q,r,why=pos(c,k,stop=x['l'][k] if 'S' in stopk else None,ln=e if 'L' in stopk else None); L.append((k,cl[k],w)); alive=1; k0=k
    b=brk(c,e['k'] if k is None else k)
    if w>0 and k is None and mode=='a': return None
    if b:
        z,kb=b
        if w>0 and k is not None and q<=kb: L.append((q,cl[q],-w)); alive=0
        if w>0 and k is not None and alive==0 and mode=='a': return fin(e,L)
        have=w if alive else 0
        if kb<n-1:
            add=(1-have) if (mode=='f' or alive) else 1-w
            L.append((kb,cl[kb],add)); have+=add; j,p,why=bstop(c,z,kb); L.append((j,p,-have))
        elif have: L.append((n-1,cl[-1],-have))
    elif w>0 and k is not None: L.append((q,cl[q],-w))
    return fin(e,L) if L else None
def fin(e,L):
    pnl=0;h=0
    ps=0.
    for k,p,d in L: ps-=d*p/ (1)*0
    # 비중은 '계획 금액의 몫' → 주식수 = 몫/매수가
    sh=0;cash=0;buys=[]
    for k,p,d in L:
        if d>0: sh+=d/p; cash-=d; buys.append((k,p,d))
        else: cash+=sh*p*(1-FEE); sh=0
    return dict(e=e,c=e['c'],n=e['n'],ne=e['ne'],k=L[0][0],q=L[-1][0],r=cash,L=L,y=max((L[-1][0]-L[0][0])/244,.01),inv=sum(b[2] for b in buys),d=G[e['c']]['ix'][L[0][0]])
def runp(f):
    R=[];busy={}
    for e in sorted(E,key=lambda e:e['d']):
        c=e['c']
        if e['k']<=busy.get(c,-1): continue
        t=f(e)
        if t is None or t['k']<=busy.get(c,-1): continue
        R.append(t); busy[c]=t['q']
    return R
CAL=np.array(sorted(set().union(*[set(d.index[d.index>='2003-12-01']) for d in D.values()])),dtype='datetime64[ns]');
def path(t):   # 하루 단위 계획 가치(처음 1) : (시작 달력번호, 값 배열)
    x=G[t['c']]; c=x['c']; k,q=t['k'],t['q']; v=np.empty(q-k+1); sh=0.; cash=1.; L=list(t['L']); i=0
    for j in range(k,q+1):
        while i<len(L) and L[i][0]==j:
            _,p,d=L[i]; i+=1
            if d>0: sh+=d/p; cash-=d
            else: cash+=sh*p*(1-FEE); sh=0.
        v[j-k]=cash+sh*c[j]
    days=np.searchsorted(CAL,x['ix'][k:q+1].values.astype(CAL.dtype)); return days,v
def acct(R,N=20,seed=0):   # 계좌: 새 계획마다 그날 계좌의 1/N 배정, 자리 없으면 건너뜀
    rg=np.random.default_rng(seed); ev={}
    for t in R:
        if 'pt' not in t: t['pt']=path(t)
        ev.setdefault(t['pt'][0][0],[]).append(t)
    cash=1.;op=[];eq=np.ones(len(CAL)); used=0; took=0
    for i in range(len(CAL)):
        val=0; keep=[]
        for o in op:
            dd,v,al,j=o
            while j+1<len(dd) and dd[j+1]<=i: j+=1
            o[3]=j
            if j==len(dd)-1: cash+=al*v[j]
            else: val+=al*v[j]; keep.append(o)
        op=keep; e=cash+val
        if i in ev:
            q=ev[i]; rg.shuffle(q)
            for t in q:
                if len(op)>=N: break
                al=min(e/N,cash)
                if al<e/N*.5: break
                dd,v=t['pt']; cash-=al; op.append([dd,v,al,0]); took+=1
        eq[i]=e; used+=len(op)
    y=len(CAL)/244; return eq,(eq[-1]**(1/y)-1)*100,((eq/np.maximum.accumulate(eq)).min()-1)*100,used/len(CAL)/N,took
def full(pick,exf): 
    R=run(pick,exf)
    for t in R: t['L']=[(t['k'],G[t['c']]['c'][t['k']],1.),(t['q'],G[t['c']]['c'][t['k']]*(1+t['r'])/(1-FEE)+0,-1.)]
    return R
dj=pk['첫 도지10']; tk=pk['닿자마자']
def redo(exf):   # 손절된 뒤에도 구역 안에서 도지가 다시 나오면 또 산다
    R=[];busy={}
    for e in sorted(E,key=lambda e:e['d']):
        c=e['c']; x=G[c]
        for k in e['near'][x['dj'][e['near']]]:
            k=int(k)
            if k>=len(x['c'])-1 or k<=busy.get(c,-1): continue
            q,r,w=exf(e,k); busy[c]=q; R.append(dict(e=e,c=c,n=e['n'],ne=e['ne'],k=k,q=q,d=x['ix'][k],r=r,w=w,y=max((q-k)/244,.01),L=[(k,x['c'][k],1.),(q,x['c'][k]*(1+r)/(1-FEE),-1.)]))
    return R
P={'닿자마자 전액·보유만':lambda:full(tk,ex['보유만']),'닿자마자 전액·선 이탈 매도':lambda:full(tk,ex['선 −7% 종가 이탈']),'도지마다 재도전·저점/선 이탈':lambda:redo(ex['저점 또는 선']),'도지 전액·저점/선 이탈':lambda:full(dj,ex['저점 또는 선']),
 '20월선 돌파만 전액':lambda:runp(lambda e:plan(e,None,0)),
 '도지 20%+살아있으면 80%':lambda:runp(lambda e:plan(e,dj,.2,'a')),'도지 20%+돌파 때 100%까지':lambda:runp(lambda e:plan(e,dj,.2,'f')),'도지 33%+돌파 때 100%까지':lambda:runp(lambda e:plan(e,dj,.33,'f')),'도지 50%+돌파 때 100%까지':lambda:runp(lambda e:plan(e,dj,.5,'f')),
 '닿자마자 20%+돌파 때 100%까지':lambda:runp(lambda e:plan(e,tk,.2,'f')),'도지 20%(선이탈만)+100%까지':lambda:runp(lambda e:plan(e,dj,.2,'f','L'))}
if __name__=='__main__':
    O={}
    for nm,f in P.items():
        R=f(); O[nm]=R; st(R,nm); A=[acct(R,20,z) for z in range(6)]; r=np.array([t['r'] for t in R]); h=len(CAL)//2; e=A[0][0]
        print(f"      계좌 20자리: 연 {np.mean([a[1] for a in A]):.1f}% ({min(a[1] for a in A):.1f}~{max(a[1] for a in A):.1f}) 낙폭 {np.mean([a[2] for a in A]):.0f}% 자리사용 {A[0][3]:.0%} 체결 {A[0][4]} | 전/후반 {(e[h]**(244/h)-1)*100:.1f}/{((e[-1]/e[h])**(244/(len(e)-h))-1)*100:.1f} | 계획당 투입 {np.mean([t.get('inv',1) for t in R]):.2f} 최악 {[(t['n'],str(t['d'])[:10],round(t['r'],2)) for t in sorted(R,key=lambda t:t['r'])[:3]]}",flush=True)
    for t in sum(O.values(),[]): t.pop('pt',None)
    pickle.dump(O,open('dj_p.pkl','wb'))
