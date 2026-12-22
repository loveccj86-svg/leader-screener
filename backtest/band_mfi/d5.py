# 엔벨 하단 우위가 진짜인가: 베타 보정, 폭 민감도, 같은 날 비교
import pickle
from d1 import *
from d4b import cboot
P=pickle.load(open('d.pkl','rb'));[P.pop(k,None) for k in('CPWR','EP','PARA')];ix=pd.read_pickle('ix.pkl');ri=ix.pct_change()
rows=[]
for k,p in P.items():
    if k in ETFS:continue
    r=pd.Series(p['c'],index=p['t']).pct_change();m=ri.reindex(p['t']);b=(r.rolling(252,min_periods=120).cov(m)/m.rolling(252,min_periods=120).var()).clip(0,3).values;iv=ix.reindex(p['t']).ffill().values;c,l,M=p['c'],p['l'],p['m'];n=len(c);vol=r.rolling(60).std().values
    for w in(.06,.08,.1,.12,.15,.2):
        lo=lag(M*(1-w));on=False;fd=False
        for i in range(int(np.searchsorted(p['t'],np.datetime64('2010-01-01')))+30 if p['t'][0]<np.datetime64('2010-01-01') else 260,n-1):
            if on and c[i-1]>=M[i-1]:on=False
            if not on and l[i]<=lo[i]:
                on=True
                if not(p['mem'][i] and p['dv'][i]>2e7) or b[i]!=b[i]:continue
                o=dict(tk=k,i=i,t=p['t'][i+1],w=w,b=b[i],vol=vol[i],rsi=p['rsi'][i],mfi=p['mfi'][i],a244=c[i-1]>p['s244'][i-1],dv=p['dv'][i],bull=bool(c[i]>=p['o'][i]))
                for ex in('mid','up','d20'):
                    z=run(p,i,0,ex)
                    im=iv[z[1]]/iv[i]-1;o[ex]=z[0]-COST;o['x_'+ex]=z[0]-im;o['a_'+ex]=z[0]-b[i]*im
                rows.append(o)
F=pd.DataFrame(rows);F['t']=pd.to_datetime(F.t);F.to_pickle('env.pkl')
R_=[]
for w,a in F.groupby('w'):
    for ex in('mid','up'):R_.append(dict(w=w,ex=ex,**st(a[ex]),xs=a['x_'+ex].mean()*100,alpha=a['a_'+ex].mean()*100,ci=cboot(a,'a_'+ex),beta=a.b.mean()))
show(R_)
a=F[F.w==.1]
for nm,f in(('2010-18',a.t<'2019'),('2019-26',a.t>='2019'),('2020·2022 빼고',~a.t.dt.year.isin([2020,2022])),('RSI<30',a.rsi<30),('RSI>=30',a.rsi>=30),('MFI<5',a.mfi<5),('RSI<20',a.rsi<20),('244위',a.a244.astype(bool)),('244아래',~a.a244.astype(bool)),('양봉',a.bull),('음봉',~a.bull)):
    z=a[f];print(nm,{k:round(v,2) for k,v in st(z.up).items()},'xs',round(z.x_up.mean()*100,2),'alpha',round(z.a_up.mean()*100,2),cboot(z,'a_up'))
