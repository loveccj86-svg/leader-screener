import pandas as pd, sys
d=pd.read_csv(sys.argv[1]); d['date']=pd.to_datetime(d.date)
p=d.pivot(index='date',columns='tk',values='Close')
def pk(tk,a,b):
    s=p[tk].dropna(); w=s[(s.index>=a)&(s.index<=b)]; return w.idxmax()
C=[("NVDA","2007-01-01","2008-06-30"),("NVDA","2018-06-01","2018-12-31"),("NVDA","2021-09-01","2022-03-01"),("AAPL","2007-10-01","2008-06-01"),("AAPL","2012-06-01","2012-12-31"),("^NDX","2007-06-01","2008-06-01"),("^SOX","2007-01-01","2008-06-01"),("NVDA","2026-08-01","2026-12-31"),("^NDX","2026-08-01","2026-12-31"),("^SOX","2026-01-01","2026-12-31"),("MSFT","2026-08-01","2026-12-31")]
for tk,a,b in C:
    t=pk(tk,a,b); s=p[tk].dropna(); s=s[s.index>=t]; s=s/s.iloc[0]*100
    h=s.iloc[:900]; lo=h.idxmin(); li=s.index.get_loc(lo)
    rec=s[(s.index>lo)&(s>=100)]; t50=s[s<=50]
    r=dict(tk=tk,peak=t.date(),d49=round(s.iloc[49]) if len(s)>49 else None,low=round(h.min()),lowdate=lo.date(),lowday=li,
      hit50=(t50.index[0].date(),s.index.get_loc(t50.index[0])) if len(t50) else None,
      rec=(rec.index[0].date(),s.index.get_loc(rec.index[0])) if len(rec) else None, n=len(s))
    if t50.size:
        j=s.index.get_loc(t50.index[0]); f=s.iloc[j:]; r['after50_min']=round((f.iloc[:900].min()/f.iloc[0]-1)*100,1)
        r['after50']=[round((f.iloc[k]/f.iloc[0]-1)*100,1) if k<len(f) else None for k in (20,60,120,250,500)]
    print(r)
