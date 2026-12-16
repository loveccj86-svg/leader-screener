import pandas as pd, json, sys
d=pd.read_csv(sys.argv[1]); d['date']=pd.to_datetime(d.date)
p=d.pivot(index='date',columns='tk',values='Close')
def seg(tk,start,base_date,n0=0,n1=None):
    s=p[tk].dropna()
    bi=s.index.get_indexer([pd.Timestamp(base_date)],method='bfill')[0]
    lo=max(0,bi+n0); hi=len(s) if n1 is None else min(len(s),bi+n1+1)
    w=s.iloc[lo:hi]; base=s.iloc[bi]
    return {"x0":int(lo-bi),"d":[i.strftime('%y%m%d') for i in w.index],"v":[round(x/base*100,1) for x in w]}
out={"align":{},"peak":{}}
for key,anc in [("ann","2007-01-09"),("rel","2007-06-29")]:
    out["align"][key]={t:seg(t,None,anc,0,2000) for t in ["AAPL","^NDX","^SOX","^GSPC"]}
out["align"]["ai"]={t:seg(t,None,"2022-11-30",0) for t in ["NVDA","^NDX","^SOX","^GSPC","MSFT"]}
for k,t,pk in [("nvda","NVDA","2026-10-06"),("aapl08","AAPL","2007-12-28"),("aapl12","AAPL","2012-09-19"),("ndx07","^NDX","2007-10-31"),("ndx26","^NDX","2026-10-06")]:
    out["peak"][k]=seg(t,None,pk,-250,600)
s=p['AAPL'].dropna(); s=s[s.index>='2007-12-28']; s=s/s.iloc[0]
print('AAPL08 first<=50 day', (s<=0.5).values.argmax())
json.dump(out,open(sys.argv[2],'w'),separators=(',',':'))
