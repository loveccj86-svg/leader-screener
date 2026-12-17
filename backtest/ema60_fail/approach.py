import sys,json,pandas as pd,numpy as np
sys.argv=['x','/home/user/leader-screener/backtest/results_idx/idx_daily.csv','/tmp/null.json']
exec(open('fail.py').read().split('res = {}')[0])
out={}
for tk in ('^IXIC','^GSPC','^SOX'):
    df=prep(tk); c,h,l,e=df.c.values,df.h.values,df.l.values,df.e.values; idx=df.index; n=len(df)
    st=np.searchsorted(idx,pd.Timestamp('1990-01-01'))+60
    rows=[]; i=st
    while i<n:
        if c[i]<e[i]:
            j=i
            while j<n and c[j]<e[j]: j+=1
            # i..j-1 below run. find first day after 20 below-days where close within 2% of EMA
            for t in range(i+20,j+1 if j<n else n):
                if t>=n: break
                if c[t]>=e[t]*0.98:
                    # outcome: reclaim (close>=EMA) within 10 days of t? and min low before reclaim / within 20d
                    rc=next((u for u in range(t,min(t+11,n)) if c[u]>=e[u]),None)
                    if t+20<n:
                        rows.append(dict(date=str(idx[t].date()),run=t-i,rec10=rc is not None,
                          r20=c[t+20]/c[t]-1,r60=c[t+60]/c[t]-1 if t+60<n else np.nan,dd20=l[t+1:t+21].min()/c[t]-1,
                          dd60=l[t+1:t+61].min()/c[t]-1 if t+60<n else np.nan))
                    break
            i=j
        i+=1
    R=pd.DataFrame(rows); out[tk]=R.to_dict('records')
    print(tk,'n',len(R),'10일내 종가회복 %.0f%%'%(R.rec10.mean()*100),'r20 %+.1f%% r60 %+.1f%%'%(R.r20.mean()*100,R.r60.mean()*100),
      '60일안-10%% %.0f%%'%((R.dd60<=-.1).mean()*100),'20일안 -5%% %.0f%%'%((R.dd20<=-.05).mean()*100), 'w60 %.0f%%'%((R.r60>0).mean()*100))
    for g,G in R.groupby('rec10'): print('   회복' if g else '   실패(저항)',len(G),'r60 %+.1f%%'%(G.r60.mean()*100),'60일안-10%% %.0f%%'%((G.dd60<=-.1).mean()*100))
json.dump(out,open('approach.json','w'),default=float,ensure_ascii=False)
