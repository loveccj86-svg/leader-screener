import pandas as pd,numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score
from core import st,show
Es=pd.read_pickle('Es.pkl');S=pd.read_pickle('spy.pkl');X=Es[Es.e=='T'].copy()
s=S.shift(1).reindex(X.t);X['m200']=(s.c/s.m200-1).values;X['mr60']=s.r60.values;X['mdd']=s.dd.values;X['lrk']=np.log(X.rk);X['a']=X.a244.astype(float)
F=['rsi','mfi','dist','lrk','a','m200','mr60','mdd'];X=X.dropna(subset=F)
a,b=X[X.t<'2019'],X[X.t>='2019'];sc=StandardScaler().fit(a[F]);m=LogisticRegression().fit(sc.transform(a[F]),a.up_0>0);p=m.predict_proba(sc.transform(b[F]))[:,1]
print('AUC 학습',roc_auc_score(a.up_0>0,m.predict_proba(sc.transform(a[F]))[:,1]),'검증',roc_auc_score(b.up_0>0,p),dict(zip(F,m.coef_[0].round(2))));q=pd.qcut(p,5,labels=False)
show([dict(q=i+1,**st(b.up_0[q==i]),xs=b.xs_up[q==i].mean()*100) for i in range(5)]);print(S.tail(2))
