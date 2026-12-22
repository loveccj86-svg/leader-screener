# 국내 전 종목(상장폐지 포함) 1996~ 수정주가 → 주봉·월봉, 반기별 시총 순위
import pandas as pd,numpy as np,glob,pickle
from concurrent.futures import ThreadPoolExecutor
P='/home/user/data/'; C=['Date','Code','Name','Market','Open','High','Low','Close','Changes','Marcap']
def rd(f):
    d=pd.read_parquet(f,columns=C); d['Code']=d.Code.astype(str); d=d[d.Code.str.fullmatch(r'\d{5}0')&d.Market.isin(['KOSPI','KOSDAQ','KOSDAQ GLOBAL'])]
    return d[~d.Name.astype(str).str.contains('스팩|기업인수목적|리츠|맥쿼리인프라|유전$|선박|투자회사|뮤추얼')]
with ThreadPoolExecutor(4) as e: L=list(e.map(rd,sorted(glob.glob(P+'marcap-*.parquet'))))
t=pd.read_csv(P+'l_2026-12-22.csv',dtype={'Code':str}); t['Date']=pd.Timestamp('2026-12-22'); L.append(t[t.Code.isin(set(L[-1].Code))][C])
d=pd.concat(L); d['Date']=pd.to_datetime(d.Date); d=d.drop_duplicates(['Code','Date'],keep='last').sort_values(['Code','Date']).reset_index(drop=True); d=d[d.Close>0]
pc=d.groupby('Code').Close.shift(); f=((d.Close-d.Changes)/pc).fillna(1.); f=f.where((f-1).abs()>.004,1.); f=f.where((f>.005)&(f<200),1.)
cf=f.groupby(d.Code).cumprod(); a=cf.groupby(d.Code).transform('last')/cf
for k in('Open','High','Low'): d[k]=d[k].astype(float).where(d[k]>0,d.Close)
d['High']=d[['Open','High','Close']].max(axis=1); d['Low']=d[['Open','Low','Close']].min(axis=1)
for k in('Open','High','Low','Close'): d[k]=d[k]*a
nm=d.groupby('Code').Name.last().astype(str).to_dict(); how=dict(Open=('Open','first'),High=('High','max'),Low=('Low','min'),Close=('Close','last'),Mc=('Marcap','last'))
d['W']=d.Date+pd.to_timedelta((4-d.Date.dt.dayofweek)%7,unit='D'); d['Mo']=d.Date+pd.offsets.MonthEnd(0)
w=d.groupby(['Code','W']).agg(**how).reset_index(); m=d.groupby(['Code','Mo']).agg(**how).reset_index()
m['rk']=m.groupby('Mo').Mc.rank(ascending=False)
sp=lambda x,k:{c:g.set_index(k).drop(columns='Code') for c,g in x.groupby('Code')}
pickle.dump((sp(w,'W'),sp(m,'Mo'),nm),open('kr.pkl','wb')); print(len(nm),len(w),len(m),(f!=1).sum())
