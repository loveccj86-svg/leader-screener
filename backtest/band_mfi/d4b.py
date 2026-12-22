import numpy as np,pandas as pd
def cboot(df,col,B=4000,key='W',seed=1):
    """주 단위로 묶어 다시 뽑기: 평균의 5%,95%, 마이너스 확률"""
    g=df.dropna(subset=[col]).groupby(df.t.dt.to_period(key))[col].agg(['sum','count']).values;r=np.random.default_rng(seed);i=r.integers(0,len(g),(B,len(g)));m=g[i,0].sum(1)/g[i,1].sum(1);return np.percentile(m*100,[5,95]).round(2),(m<=0).mean().round(3)
