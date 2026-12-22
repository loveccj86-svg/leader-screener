import pandas as pd,pickle,numpy as np
w=pd.read_parquet('../us/w.parquet'); m=pd.read_parquet('../us/m.parquet'); w['t']=w.t.astype(str); m['t']=m.t.astype(str)
w=w[(w.d>='1980-01-01')&(w.Low>0)]; m=m[(m.d>='1980-01-01')&(m.Low>0)].copy(); m['rk']=m.groupby('d').Amount.rank(ascending=False)
sp=lambda x:{t:g.set_index('d').drop(columns='t').astype(float) for t,g in x.groupby('t')}
W,M=sp(w),sp(m); W={k:v for k,v in W.items() if k in M}; M={k:M[k] for k in W}
bad=[k for k,v in M.items() if (v.Close.pct_change().abs()>8).any()]; print(len(W),w.d.max(),'한 달 9배 이상 이상치',bad)
for k in bad: W.pop(k);M.pop(k)
pickle.dump((W,M,{}),open('us.pkl','wb'))
