import pandas as pd, json, sys
d=pd.read_csv(sys.argv[1]); d['date']=pd.to_datetime(d.date)
p=d.pivot(index='date',columns='tk',values='Close')
A={"nvda26":("NVDA","2026-10-06"),"nvda07":("NVDA","2007-10-17"),"nvda18":("NVDA","2018-10-01"),"nvda21":("NVDA","2021-11-29"),"aapl07":("AAPL","2007-12-28"),"aapl12":("AAPL","2012-09-19"),
   "ndx26":("^NDX","2026-10-06"),"ndx07":("^NDX","2007-10-31"),"sox26":("^SOX","2026-06-22"),"sox07":("^SOX","2007-07-17")}
out={}
for k,(tk,pk) in A.items():
    s=p[tk].dropna(); bi=s.index.get_loc(pd.Timestamp(pk)); base=s.iloc[bi]
    after=s.iloc[bi:]/base
    h=(after<=0.5).values; t50=int(h.argmax()) if h.any() else None
    lo=max(0,bi-250); hi=min(len(s),bi+1001)
    w=s.iloc[lo:hi]
    out[k]={"x0":int(lo-bi),"t50":t50,"d":[i.strftime('%y%m%d') for i in w.index],"v":[round(x/base*100,2) for x in w]}
json.dump(out,open(sys.argv[2],'w'),separators=(',',':'))
print({k:v['t50'] for k,v in out.items()})
