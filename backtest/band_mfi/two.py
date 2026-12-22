# 원작자 방식 그대로: 1차(밴드 하단 + 일봉 RSI14<35 또는 MFI14<30, 닿은 날 확인 후 다음 시가) 절반, 2차(3단 통과) 절반 → 한꺼번에 매도
import pickle
from h24 import *
E=pd.read_pickle('ev24_30.pkl');S={k:np.sort(g.i0.values) for k,g in E[E.e=='ALL'].groupby('tk')};R=[]
def go(p,i1,i2,tg,stop,mx=60*7):
    """i1 1차 시가, i2 2차 시가(없으면 -1). 수익은 계획 금액(절반+절반) 기준. 손절은 평단 기준"""
    o,h,l,c=p['o'],p['h'],p['l'],p['c'];ep=o[i1];q=.5;add=False;e=min(len(c)-1,i1+mx);u=o[i1]
    for i in range(i1,e+1):
        if i==i2:u=2/(1/ep+1/o[i]);add=True;q=1.
        if stop and l[i]<=u*(1-stop):return q*(min(o[i],u*(1-stop))/u-1),add,i
        if i>i1 and i!=i2 and h[i]>=tg[i]:return q*(max(o[i],tg[i])/u-1),add,i
    return q*(c[e]/u-1),add,e
for k in O:
    p=P[k]
    if k in ETFS or p['bad']:continue
    ctx(p);D=p['D'];n=len(D['c']);r=rsi(D['c'],14);m=mfi(D['h'],D['l'],D['c'],D['v'],14);lo=lag(np.fmax(D['bl'],D['el']));fd=np.r_[0,np.flatnonzero(np.diff(p['di']))+1];s=S.get(k,np.array([],int));iv=IX.reindex(p['t']).ffill().values
    busy=-1;t=False
    for d in range(40,n-1):
        if D['c'][d-1]>=D['m'][d-1]:t=False
        if D['l'][d]<=lo[d]:t=True
        i1=fd[d+1]
        if not t or i1<=busy or not(p['mem'][d] and D['dv'][d]>2e7) or not(r[d]<35 or m[d]<30) or D['c'][d]>=D['m'][d]:continue
        a=s[s>i1];i2=int(a[0]) if len(a) else -1;w=dict(tk=k,t=p['t'][i1])
        for nm,tg in(('mid',p['tm']),('up',p['tu'])):
            for st_ in(0,.03,.05,.2):
                v,ad,x=go(p,i1,i2,tg,st_);w[f'two_{nm}_{int(st_*100)}']=v-COST*(1 if ad else .5);one,_,x1=go(p,i1,-1,tg,st_);w[f'one_{nm}_{int(st_*100)}']=2*one-COST
                if st_==0:w['add_'+nm]=ad;w['x_'+nm]=x
        busy=w['x_mid'];R.append(w);t=False
R=pd.DataFrame(R);R.to_pickle('two.pkl');print(len(R),'2차까지 간 비율',R.add_mid.mean().round(3),R.add_up.mean().round(3))
show([dict(k=c,**st(R[c]),p5=np.percentile(R[c],5)*100,mn=R[c].min()*100) for c in R if c[:3] in('two','one')])
print('나눈 것: 2차까지 간 경우');show([dict(k=x,**st(R[R.add_up==x].two_up_0),one=R[R.add_up==x].one_up_0.mean()*100) for x in(True,False)])
# 검산: 신호 거래 500건을 다른 식으로 다시 계산 + 시장 비교를 첫 시간 어긋남 없이
X=E[(E.e=='ALL')&E.mem&(E.dv>2e7)];bad=0
for q in X.sample(500,random_state=3).itertuples():
    p=P[q.tk];ctx(p)
    for nm,tg in(('mid','tm'),('up','tu')):
        a=np.arange(q.i0+1,min(len(p['c']),q.i0+421));hit=a[p['h'][a]>=p[tg][a]];x=hit[0] if len(hit) else a[-1];px=max(p['o'][x],p[tg][x]) if len(hit) else p['c'][x]
        bad+=abs(px/q.ep-1-COST-getattr(q,nm+'_0'))>1e-6
print('검산 불일치',bad,'/1000')
def alt(E,e,nm):
    v=[]
    X=E[(E.e==e)&E.mem&(E.dv>2e7)]
    for q in X.itertuples():
        p=P[q.tk];iv=IV[q.tk];x=int(getattr(q,'x_'+nm));g=getattr(q,nm+'_0')+COST;v.append((1+g)/(p['c'][q.i0]/q.ep)-iv[x]/iv[q.i0])
    X=X.assign(z=v);return round(np.mean(v)*100,2),cboot(X,'z')[0]
IV={k:IX.reindex(P[k]['t']).ffill().values for k in O}
for e in('ALL','PASS','BAN'):
    for nm in('mid','up'):print('시장 대비(첫 봉 종가부터 맞춤)',e,nm,alt(E,e,nm))
for MT in(5,20):
    Y=make(30,MT);Y=Y[Y.mem&(Y.dv>2e7)];print('MFI<',MT);show([dict(e=e,ex=ex,**st(Y[Y.e==e][ex+'_0']),xs=Y[Y.e==e]['xs_'+ex].mean()*100) for e in('ALL','PASS','BAN') for ex in('mid','up')])
