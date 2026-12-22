import pickle;from core import *
P=pickle.load(open('h.pkl','rb'));DP=pickle.load(open('d.pkl','rb'));L={}
for k,p in P.items():
    q=DP.get(k)
    if q is None or k in ETFS or p['bad']:continue
    B,D=p['B'],p['D'];a=pd.Series((B['rsi']<30)&(B['mfi']<10)).groupby(B['d']).max().values;s=pd.Series(a,index=D['day'])
    for n in(6,7,8,9,10,14):
        m=pd.Series(mfi(q['h'],q['l'],q['c'],q['v'],n),index=q['t']);L.setdefault(n,[]).append(pd.DataFrame(dict(b=s,m=m,r=pd.Series(q['rsi'],index=q['t']))).dropna().iloc[60:])
for n,v in L.items():
    X=pd.concat(v);b=X.b.astype(bool)
    for t in(2,4,6,8,10,12,15,20,25):
        y=(X.r<30)&(X.m<t);pr,rc=b[y].mean(),y[b].mean()
        if 2*pr*rc/(pr+rc+1e-9)>.33:print(n,t,round(y.mean(),4),'prec',round(pr,3),'rec',round(rc,3),'F1',round(2*pr*rc/(pr+rc),3))
