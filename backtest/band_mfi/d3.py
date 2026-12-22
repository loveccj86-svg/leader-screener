# 자료의 나머지 주장 확인 (일봉 2010~)
import pickle,sys
from d1 import *
P=pickle.load(open('/home/user/band/d.pkl','rb'));[P.pop(k,None) for k in('CPWR','EP','PARA')];ix=pd.read_pickle('/home/user/band/ix.pkl')
E=pd.read_pickle('ev_d.pkl');Q=pd.read_pickle('base_d.pkl')
s=P['SPY'];S=pd.DataFrame(dict(c=s['c'],m200=s['s200']),index=pd.DatetimeIndex(s['t']));S['r60']=S.c/S.c.shift(60)-1;S['dd']=S.c/S.c.rolling(252).max()-1
S['reg']=np.where(S.c<S.m200,'하락장(200일선 아래)',np.where(S.r60>.05,'상승장(60일 +5% 초과)','횡보장(200일선 위, 60일 +5% 이하)'));rg=S.reg.shift(1);S.to_pickle('spy.pkl')
for X in(E,Q):X['t']=pd.to_datetime(X.t);X['reg']=rg.reindex(X.t).values;X['y']=X.t.dt.year
Es,Qs=E[~E.etf].copy(),Q[~Q.etf].copy()
for X in(Es,Qs):X['rk']=X.groupby(X.t.dt.to_period('Q')).dv.rank(pct=True) if 0 else np.nan
# 그날 기준 거래대금 순위(시총 대용)
dv=pd.DataFrame({k:pd.Series(np.where(p['mem'],p['dv'],np.nan),index=p['t']) for k,p in P.items() if k not in ETFS});RK=dv.rank(axis=1,ascending=False);RK.index=pd.DatetimeIndex(RK.index);rs=RK.stack()
for X in(Es,Qs):X['rk']=rs.reindex(pd.MultiIndex.from_arrays([X.t,X.tk])).values
Es.to_pickle('Es.pkl');Qs.to_pickle('Qs.pkl')
def tab(name,Xe,Xq,keys,ex='mid'):
    print('##',name);R=[]
    for lab,f in keys:
        a=Xe[f(Xe)];b=Xq[f(Xq)];x,y=st(a[ex+'_0']),st(b[ex+'_0']);R.append(dict(k=lab,**x,xs=a['xs_'+ex].mean()*100,b_n=y.get('n'),b_pf=y.get('pf'),b_exp=y.get('exp'),b_win=y.get('win')))
    show(R)
for e in('T','R'):
    X=Es[Es.e==e]
    for ex in('mid','up'):
        tab(f'{e} 국면 {ex}',X,Qs,[(r,lambda z,r=r:z.reg==r) for r in S.reg.unique()],ex)
    tab(f'{e} 244일선',X,Qs,[('위',lambda z:z.a244==True),('아래',lambda z:z.a244==False)])
    tab(f'{e} 거래대금순위',X,Qs,[(f'{a}~{b}',lambda z,a=a,b=b:(z.rk>a)&(z.rk<=b)) for a,b in((0,10),(10,30),(30,100),(100,250),(250,600))])
    tab(f'{e} 연도',X,Qs,[(y,lambda z,y=y:z.y==y) for y in range(2010,2027)])
X=Es[Es.e=='T'];show([dict(k=k,**st(X[f].mid_0),up=X[f].up_0.mean()*100) for k,f in(('볼밴만',X.bb&~X.env),('엔벨만',~X.bb&X.env),('둘다',X.bb&X.env))])
# 상단 → 하단까지 내려오는가 / 하단 터치 뒤 1주 반등
u=[];z0=[];w=[];w0=[]
for k,p in P.items():
    if k in ETFS:continue
    c,h,l=p['c'],p['h'],p['l'];lo=lag(np.fmax(p['bl'],p['el']));lob=lag(p['bl']);up=lag(p['bu']);n=len(c);i=260
    tl=l<=lob;last=-99
    for i in range(260,n-61):
        if not p['mem'][i] or p['dv'][i]<2e7:continue
        f=[tl[i+1:i+d+1].any() for d in(20,40,60)]
        if h[i]>=up[i] and h[i-1]<up[i-1]:u.append(f+[c[i+1:i+61].max()>c[i]*1.1])
        if i%10==0:
            z0.append(f+[c[i+1:i+61].max()>c[i]*1.1]);w0.append([h[i+1:i+6].max()/c[i]-1,c[i+5]/c[i]-1])
print('상단 닿은 뒤 20/40/60일 안에 볼밴 하단 닿는 비율',np.mean(u,0).round(3),len(u),'아무 날',np.mean(z0,0).round(3))
for e in('T','R','RM','XM'):
    a=[]
    for r in Es[Es.e==e].itertuples():
        p=P[r.tk];i=r.i
        if i+6<len(p['c']):a.append([p['h'][i+1:i+6].max()/p['c'][i]-1,p['c'][i+5]/p['c'][i]-1])
    a=np.array(a);print(e,'5일 안 고점 +3%:',(a[:,0]>=.03).mean().round(3),'+5%:',(a[:,0]>=.05).mean().round(3),'5일 뒤 플러스',(a[:,1]>0).mean().round(3),len(a))
a=np.array(w0);print('아무 날',(a[:,0]>=.03).mean().round(3),(a[:,0]>=.05).mean().round(3),(a[:,1]>0).mean().round(3))
