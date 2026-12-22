import pickle,pandas as pd,sys; sys.path.insert(0,'.'); from scan import run
px=pickle.load(open('../w/px.pkl','rb')); P={c:p for c,p in px.items() if p['mc']>=5e11 and p['amt20']>=1e9}
R,a,b=run({c:p['w'] for c,p in P.items()}); 
for k,f in(('name','name'),('mc','mc'),('mk','mk')): R[k]=R.code.map(lambda c:P[c][f])
R.to_pickle('kr.pkl'); print('대상',len(P),'8년↑',a,'선 있음',b,'하단',len(R)); print(R.era.value_counts())
O=pd.read_pickle('../w/final.pkl'); print('빠진 기존',set(O.name)-set(R[R.era>=3].name)); print(R.sort_values('mc',ascending=False)[['name','mc','era','E','g','now','minc','yrs']].round(3).to_string())
