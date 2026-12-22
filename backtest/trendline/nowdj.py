from dj3 import *
R=pd.read_pickle('../w2/kr.pkl'); import glob
src=open('prep_kr.py').read().split("d['W']=")[0]; miss=[c for c in R.code if c not in G]; print('일봉 없음',miss)
o=[]
for q in R.to_dict('records'):
    c=q['code']; 
    m=M.get(c); w=W[c]; hi=w.High.iloc[-260:].max(); e20=m.Close.ewm(span=20,adjust=False).mean(); px=m.Close.iloc[-1]
    x=G.get(c); djs=[str(x['ix'][k])[5:10] for k in range(len(x['c'])-20,len(x['c'])) if x['dj'][k]] if x else None
    o.append((q['n'] if 'n' in q else q['name'],q['era'],round(q['now']*100,1),round((px/hi-1)*100),round(e20.iloc[-2]),round((e20.iloc[-2]/px-1)*100,1),bool(m.Close.iloc[-2]>e20.iloc[-2]),round(m.Low.iloc[-1]/px-1,3),djs))
D_=pd.DataFrame(o,columns='종목 닿음 선대비 5년고점대비 돌파가 돌파까지 이미위 이달저점 도지20일'.split()); print(D_.sort_values('5년고점대비',ascending=False).to_string())
