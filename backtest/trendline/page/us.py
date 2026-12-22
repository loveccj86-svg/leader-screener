import pandas as pd,re,sys; sys.path.insert(0,'.'); from scan import run
U=pd.read_csv('../us/universe.csv',keep_default_na=False,na_values=['']).drop_duplicates('symbol').set_index('symbol'); w=pd.read_parquet('../us/w.parquet'); print('대상',len(U),'받음',w.t.nunique(),w.d.max())
P={}
for t,g in w.groupby('t',observed=True):
    g=g.set_index('d'); g=g[(g.index>='1990-01-01')&(g.Low>0)]
    if t in U.index and len(g) and g.index[-1]==w.d.max() and g.Amount.tail(21).iloc[:-1].mean()/5>=1e7: P[t]=g
R,a,b=run(P)
def nm(s):
    s=re.sub(r'\s*(Class [A-C]\b.*|Common (Stock|Shares?|Units?).*|Ordinary Shares?.*|American Depositary.*|\(?(New|DE|Delaware|The)\)?$|Depositary (Shares?|Receipts?).*|Registered Shares?.*|Capital Stock.*|Sponsored.*|ADS\b.*|ADR\b.*|\$?[\d.]+ par value.*)','',str(s),flags=re.I); return s.strip(' ,-') 
R['name']=R.code.map(lambda c:nm(U['name'][c]) or c); R['mc']=R.code.map(U.mc).fillna(0); R['mk']=R.code.map(lambda c:'S&P 500' if U.sp[c] in(True,'True') else 'S&P 500 밖')
R=R[((R.mc>=1e10)|(R.mk=='S&P 500'))&(R.name.str.lower()!='nan')]
# 같은 회사의 다른 종류 주식은 하나만
R=R.sort_values('mc',ascending=False).drop_duplicates('name'); R.to_pickle('us.pkl'); print('거래대금 통과',len(P),'8년↑',a,'선 있음',b,'하단',len(R)); print(R.era.value_counts()); print(R[['code','name','mk','mc','era','g','now','minc','yrs','dd','px']].round(3).to_string())
