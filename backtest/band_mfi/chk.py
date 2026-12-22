import pandas as pd,glob
R='/home/user/leader-screener/backtest/results_band/'
h=pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(R+'h_*'))]);h['tk']=h.tk.astype(str)
print(h.t.min(),h.t.max(),h.tk.nunique());a=h[h.tk=='AAPL'];print(a.head(8));print(h.t.dt.strftime('%H:%M').value_counts().head(12))
print('zero vol',(h.Volume==0).groupby(h.t.dt.hour).mean());print(a.groupby(a.t.dt.hour).Volume.mean())
d=pd.read_parquet(R+'d_0.parquet');print(d.tk.nunique(),d.t.min(),d.t.max())
da=pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(R+'d_*'))]);x=da[(da.tk=='AAPL')&(da.t>='2025-01-01')].set_index('t').Volume
y=a.groupby(a.t.dt.normalize()).Volume.sum();print((y/x).dropna().describe())
