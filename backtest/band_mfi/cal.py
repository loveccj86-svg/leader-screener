import pickle;from core import *
P=pickle.load(open('h.pkl','rb'));DP=pickle.load(open('d.pkl','rb'))
for k,p in DP.items():
    j=np.flatnonzero((p['jump']>.6)&p['mem'])
    for i in j:print(k,p['t'][i],p['c'][i-1],p['c'][i],p['c'][min(i+3,len(p['c'])-1)])
R=[];rat=[]
for k,p in P.items():
    B,D=p['B'],p['D'];q=DP.get(k)
    if q is None or k in ETFS:continue
    a=pd.DataFrame(dict(r=pd.Series(B['rsi']).groupby(B['d']).min(),m=pd.Series(B['mfi']).groupby(B['d']).min(),both=pd.Series((B['rsi']<30)&(B['mfi']<10)).groupby(B['d']).max(),r_e=pd.Series(B['rsi']).groupby(B['d']).last(),m_e=pd.Series(B['mfi']).groupby(B['d']).last()));a.index=D['day']
    b=pd.DataFrame({n:q[n] for n in('rsi','mfi','c')},index=q['t']);x=a.join(b.rename(columns=dict(rsi='rd',mfi='md')),how='inner');rt=(pd.Series(D['c'],index=D['day'])/x.c).dropna();rat.append((k,rt.max()/rt.min()))
    x['tk']=k;R.append(x.iloc[60:])
X=pd.concat(R).dropna();print('상관',X[['r_e','rd']].corr().iloc[0,1],X[['m_e','md']].corr().iloc[0,1]);print('빈도 240: rsi<=30',(X.r<=30).mean(),'mfi<10',(X.m<10).mean(),'both',X.both.mean())
for a in(25,28,30,32):print('rd<',a,(X.rd<a).mean())
for a in(3,5,8,10):print('md<',a,(X.md<a).mean())
for a in(25,28,30):
    for b in(2,4,6,8,10):
        y=(X.rd<a)&(X.md<b);print(a,b,'freq',round(y.mean(),4),'prec',round(X.both[y].mean(),3),'recall',round(y[X.both.astype(bool)].mean(),3))
print(sorted(rat,key=lambda z:-z[1])[:15])
