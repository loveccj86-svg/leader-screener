import pandas as pd, numpy as np, sys
d=pd.read_csv(sys.argv[1]); d['date']=pd.to_datetime(d.date)
p=d.pivot(index='date',columns='tk',values='Close')
def seg(anchor,tk,end=None):
    s=p[tk].dropna(); s=s[s.index>=pd.Timestamp(anchor)]
    if end: s=s[s.index<=pd.Timestamp(end)]
    return s/s.iloc[0]*100
for name,anc,tks in [('AI',"2022-11-30",['NVDA','MSFT','^NDX','^SOX','^GSPC']),('iPhone발표',"2007-01-09",['AAPL','^NDX','^SOX','^GSPC']),('iPhone출시',"2007-06-29",['AAPL','^NDX','^SOX','^GSPC'])]:
    print('==',name,anc)
    for t in tks:
        s=seg(anc,t)
        n=len(p.loc[p.index>=pd.Timestamp("2022-11-30")])  # AI elapsed days
        if name=='AI':
            pk=s.idxmax(); print(t, 'now %.0f'%s.iloc[-1],'max %.0f'%s.max(), pk.date(), 'dd_now %.1f%%'%((s.iloc[-1]/s.max()-1)*100), 'peak day',s.index.get_loc(pk))
        else:
            now=s.iloc[n-1]; ss=s.iloc[:n]; 
            pk=s.iloc[:3000].idxmax()
            print(t,'at day%d (%s) %.0f'%(n-1,s.index[n-1].date(),now),'max-to-then %.0f'%ss.max(), 'maxdd-to-then %.1f%%'%((ss/ss.cummax()-1).min()*100))
            for k in [250,500,750,1250]:
                if n-1+k<len(s): print('   +%dd %s %.0f (%.1f%%)'%(k,s.index[n-1+k].date(),s.iloc[n-1+k],(s.iloc[n-1+k]/now-1)*100))
    if name=='AI':
        s=seg(anc,'NVDA'); print('NVDA maxdd so far %.1f%%'%((s/s.cummax()-1).min()*100), s.index[(s/s.cummax()-1).argmin()].date())
        for t in ['NVDA','^SOX','^NDX']:
            s=seg(anc,t); print(t,'last 120d:', [ (str(i.date()),round(v)) for i,v in s.iloc[-120::20].items()])
