# 몇 년씩 떨어진 종목의 특징: 닿은 날 알 수 있는 것만
from dj import *
E=pickle.load(open('dj_e.pkl','rb')); F=pd.read_pickle('dj_f.pkl'); X=[]
I=pd.read_csv('idx.csv',parse_dates=['date']); ks=I[I.tk=='^KS11'].set_index('date').Close; kup=(ks>ks.rolling(200).mean())
for e in E:
    c=e['c'];k=e['k'];x=G[c];cl=x['c'];m=M[c]; j=m.index.searchsorted(x['ix'][k])-1; a=m.Close.ewm(span=20,adjust=False).mean(); w=min(k,244*5)
    X.append(dict(고점대비=cl[k]/x['h'][max(0,k-1220):k+1].max()-1,월선기울기=a.iloc[j]/a.iloc[j-6]-1,월선대비=cl[k]/a.iloc[j]-1,선기울기=np.exp(e['s']*52.18)-1,rk=m.rk.iloc[j],낙하6=cl[k]/cl[max(0,k-122)]-1,시장=bool(kup.asof(x['ix'][k]))))
F=pd.concat([F,pd.DataFrame(X)],axis=1); F.to_pickle('dj_x.pkl'); Q=F[F.r3.notna()]; Q=Q.assign(bad=Q.r3<-.3,deep=Q.m3<-.5,h=np.where(Q.d<'2015-07-01','전','후')); print(len(Q),Q.bad.mean().round(3),Q.deep.mean().round(3))
B=dict(고점대비=[-1,-.6,-.45,-.3,0],월선기울기=[-1,-.1,-.03,.03,9],월선대비=[-1,-.25,-.12,0,9],선기울기=[0,.07,.12,.2,.4],ne=[1,2,3,99],rk=[0,50,100,200,999],낙하6=[-1,-.3,-.15,0,9],시장=None)
for k,b in B.items():
    g=Q.groupby(pd.cut(Q[k],b) if b else Q[k]); print('■',k); print(pd.DataFrame(dict(n=g.size(),중앙3년=g.r3.median().round(2),평균3년=g.r3.mean().round(2),손실30=g.bad.mean().round(2),도중반토막=g.deep.mean().round(2),전반=Q[Q.h=='전'].groupby(pd.cut(Q[Q.h=='전'][k],b) if b else k).bad.mean().round(2),후반=Q[Q.h=='후'].groupby(pd.cut(Q[Q.h=='후'][k],b) if b else k).bad.mean().round(2))).to_string())
q=Q.sort_values('r3').drop_duplicates('c'); print(q[['n','d','ne','r1','r3','m5','고점대비']].head(15).round(2).to_string())
# 이탈 뒤에도 20월선 돌파가 24개월 안에 나왔는지
z=F[F.c=='011170']; print(z[['n','d','ne','r1','r2','r3','m3','r5','brk']].round(2).to_string())
