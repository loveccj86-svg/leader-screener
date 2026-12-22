# 주봉 밴드, 물타기, ETF, 엔벨 조합, 손절선, 부트스트랩
import pickle,sys
from d1 import *
P=pickle.load(open('d.pkl','rb'));[P.pop(k,None) for k in('CPWR','EP','PARA')];ix=pd.read_pickle('ix.pkl');Es=pd.read_pickle('Es.pkl');Qs=pd.read_pickle('Qs.pkl');E=pd.read_pickle('ev_d.pkl');Q=pd.read_pickle('base_d.pkl')
def cboot(df,col,B=4000,key='W',seed=1):
    """주 단위로 묶어 다시 뽑기: 평균의 5%,95%, 마이너스 확률"""
    g=df.dropna(subset=[col]).groupby(df.t.dt.to_period(key))[col].agg(['sum','count']).values;r=np.random.default_rng(seed);i=r.integers(0,len(g),(B,len(g)));m=g[i,0].sum(1)/g[i,1].sum(1);return np.percentile(m*100,[5,95]).round(2),(m<=0).mean().round(3)
T=Es[Es.e=='T'];Rr=Es[Es.e=='R']
print('== 초과수익 부트스트랩');
for e in('T','R','RM','XM'):
    x=Es[Es.e==e];print(e,*[ (ex,round(x['xs_'+ex].mean()*100,2),cboot(x,'xs_'+ex)) for ex in('mid','up','m10','d20')],'기대값',cboot(x,'mid_0'),cboot(x,'up_0'))
print('== 엔벨 닿음 여부 × RSI');
Es['big']=Es.rk<=100
for nm,f in(('엔벨 닿음 T',T.env),('엔벨 닿음+244위',T.env&(T.a244==True)),('엔벨 닿음+상위100',T.env&(T.rk<=100)),('볼밴만',~T.env)):
    a=T[f];print(nm,'주 수',a.t.dt.to_period('W').nunique());show([dict(ex=ex,**st(a[ex+'_0']),xs=a['xs_'+ex].mean()*100) for ex in('mid','up','m10','d20')])
    print(cboot(a,'xs_mid'),cboot(a,'xs_up'),a.groupby(a.t.dt.year).up_0.agg(['size','mean']).round(3).T.to_string())
# 주봉
rows=[];base=[]
for k,p in P.items():
    if k in ETFS and k not in('QQQ','SPY','SOXX','SMH','XLK'):continue
    w=pd.DataFrame({n:p[n] for n in 'ohlcv'},index=pd.DatetimeIndex(p['t']));w['i']=np.arange(len(w));q=w.groupby(pd.Grouper(freq='W-FRI')).agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'),v=('v','sum'),i=('i','last')).dropna()
    c=q.c.values;m,bl,bu,el,eu=bands(c);lo=lag(np.fmax(bl,el));N=np.full(len(c),np.nan);x0=np.zeros(len(c),dtype=np.int64);a=(q.o.values,q.h.values,q.l.values,c);on=False;iv=ix.reindex(q.index,method='ffill').values
    for i in range(25,len(c)-2):
        d=int(q.i.iloc[i]);t=p['t'][d]
        if t<np.datetime64('2010-01-01'):continue
        etf=k in ETFS
        if not etf and not p['mem'][d]:continue
        def go(tag):
            o=dict(tk=k,t=t,e=tag,dv=p['dv'][d],etf=etf)
            for ex,t1 in(('mid',lag(m)),('up',lag(bu))):
                for s in(0,.05,.1,.2):
                    z=sim(*a,i+1,a[0][i+1],s,t1,N,1.,x0,52,False);o[f'{ex}_{int(s*100)}']=z[0]-COST
                    if s==0:o['xs_'+ex]=z[0]-(iv[z[1]]/iv[i]-1);o['op_'+ex]=z[2]==0;o['hd_'+ex]=z[1]-i
            return o
        if on and c[i-1]>=m[i-1]:on=False
        if not on and a[2][i]<=lo[i]:on=True;rows.append(go('T'))
        if i%4==0:base.append(go('B'))
W=pd.concat([pd.DataFrame(rows),pd.DataFrame(base)]);W['t']=pd.to_datetime(W.t);RKq=W[~W.etf];rk=pd.read_pickle('Es.pkl')
dv=pd.DataFrame({k:pd.Series(np.where(p['mem'],p['dv'],np.nan),index=pd.DatetimeIndex(p['t'])) for k,p in P.items() if k not in ETFS}).rank(axis=1,ascending=False).stack();W['rk']=dv.reindex(pd.MultiIndex.from_arrays([W.t,W.tk])).values;W.to_pickle('weekly.pkl')
print('== 주봉 하단');
for nm,f in(('거래대금 1~10위',W.rk<=10),('1~30위',W.rk<=30),('31위~',W.rk>30),('지수·섹터 ETF',W.etf)):
    a=W[f];print(nm);show([dict(e=e,ex=ex,s=s,**st(a[a.e==e][f'{ex}_{s}']),xs=a[a.e==e]['xs_'+ex].mean()*100,hd=a[a.e==e]['hd_'+ex].mean()) for e,ss in(('T',(0,5,10,20)),('B',(0,))) for ex in('mid','up') for s in ss])
# 물타기: 밴드 가격 1회 / RSI·MFI 신호에 2차 / −5%마다 추가(최대 5회)
def ladder(r,mode):
    p=P[r.tk];i=r.i;o,h,l,c=p['o'],p['h'],p['l'],p['c'];lv=[r.ep];n=len(c);sg=False
    for j in range(i,min(n,i+61)):
        if j>i:
            tg=p['tu'][j] if EXM=='up' else p['tm'][j]
            if h[j]>=tg:
                px=max(o[j],tg);u=[px/e-1-COST for e in lv];return sum(u)/MX[mode],np.mean(u),len(lv)
            if mode=='sig' and sg and len(lv)<2:lv.append(o[j]);sg=False
        if mode=='dca':
            while len(lv)<5 and l[j]<=r.ep*(1-.05*len(lv)):
                lv.append(min(o[j],r.ep*(1-.05*len(lv))) if j>i else r.ep*(1-.05*len(lv)))
        if mode=='sig' and len(lv)<2 and p['rsi'][j]<30 and p['mfi'][j]<5:sg=True
    j=min(i+60,n-1)
    u=[c[j]/e-1-COST for e in lv];return sum(u)/MX[mode],np.mean(u),len(lv)
MX=dict(one=1,sig=2,dca=5);T0=E[(E.e=='T0')&~E.etf].copy();lo={k:lag(np.fmax(p['bl'],p['el'])) for k,p in P.items()};T0['ep']=[min(P[r.tk]['o'][r.i],lo[r.tk][r.i]) for r in T0.itertuples()]
for EXM in('mid','up'):
    R_=[]
    for md in MX:
        z=[ladder(r,md) for r in T0.itertuples()];z=np.array([x for x in z if x]);f=z[:,2]>1
        R_.append(dict(m=md,ex=EXM,kind='계획금액',**st(z[:,0]),worst5=np.percentile(z[:,0],5)*100,lots=z[:,2].mean()));R_.append(dict(m=md,ex=EXM,kind='실제투입',**st(z[:,1]),worst5=np.percentile(z[:,1],5)*100,lots=z[:,2].mean()))
        if f.any():R_.append(dict(m=md,ex=EXM,kind='추가매수 된 것만',**st(z[f,1]),worst5=np.percentile(z[f,1],5)*100,lots=z[f,2].mean()))
    show(R_)
print('== ETF');
for k in('SPY','QQQ','SOXX','SMH','SOXL','TQQQ','SOXS','SQQQ','GDX'):
    a=E[(E.tk==k)&(E.e=='R')];b=Q[Q.tk==k];t_=E[(E.tk==k)&(E.e=='T')];show([dict(k=k,e=n,**st(x[c])) for n,x,c in(('T 중심',t_,'mid_0'),('T 상단',t_,'up_0'),('T 상단 손절5',t_,'up_5'),('R 상단',a,'up_0'),('아무날 상단',b,'up_0'))])
print('== 평가손 분포(상단 매도형 half 기준)');x=T.dropna(subset=['half_0']);
for nm,f in(('이긴',x.half_0>0),('진',x.half_0<=0)):print(nm,(x[f].mae.describe(percentiles=[.05,.1,.5])*100).round(1).to_dict())
