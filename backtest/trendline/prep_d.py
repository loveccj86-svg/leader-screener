# 추세선에 닿은 적 있는 국내 종목의 수정 일봉
import re
src=open('prep_kr.py').read().split("d['W']=")[0]; exec(src)
T=pd.read_pickle('kr_t.pkl'); d=d[d.Code.isin(set(T.c))]
pickle.dump({c:g.set_index('Date')[['Open','High','Low','Close','Marcap']] for c,g in d.groupby('Code')},open('kr_d.pkl','wb')); print(d.Code.nunique(),len(d))
