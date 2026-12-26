import sys,pickle
from eng import *
w=sys.argv[1];D=pickle.load(open(w+'.pkl','rb'));POOL=w in('us','kr','hourly');rng=np.random.default_rng(7)
def base(A,z,side):
    """같은 종목에서 아무 때나 같은 기간 들고 있었을 때의 평균(비용 포함)"""
    o=A['o'];h=(z.x-z.e).clip(lower=1).values;ok=A.get('ok');u={}
    for q in np.unique(h):
        if q>=len(o)-61:u[q]=np.nan;continue
        r=side*(o[60+q:]/o[60:-q]-1);
        if ok is not None:
            m=ok[59:59+len(r)];r=r[m]
        u[q]=r.mean()-COST if len(r) else np.nan
    return np.array([u[q] for q in h])
def pool(D,yr=False,**k):
    R=[]
    for t,(A,I) in D.items():
        z=run(A,I,ok=A.get('ok'),**k)
        if len(z):z['tk']=t;z['t']=A['t'][z.e.values];z['b']=base(A,z,k.get('side',1));R.append(z)
    return pd.concat(R,ignore_index=True) if R else pd.DataFrame(columns=CO+['tk','t','b'])
def line(n,z):
    s=dict(name=n,**st(z.r));s['base']=round(z.b.mean()*100,2);s['ex']=round((z.r-z.b).mean()*100,2);s['hold']=round((z.x-z.e).mean(),1)
    d=(z.r-z.b).groupby(z.t.dt.to_period('W')).agg(['sum','count']).dropna().values
    if len(d)>10:
        i=rng.integers(0,len(d),(2000,len(d)));q=d[i,0].sum(1)/d[i,1].sum(1)*100;s['ex90']=f'{np.percentile(q,5):.2f}~{np.percentile(q,95):.2f}'
    return s
def tests(D,full=True):
    L=[]
    for n,k in [('삼각형 매수→반대삼각형',dict(en='tl',ex='ts')),('점수4 매수→점수4 매도',dict(en='b',ex='s')),('점수5 매수→점수4 매도',dict(en='sb',ex='s')),('점수4 매수→매도삼각형',dict(en='b',ex='ts')),
                ('[숏]삼각형',dict(en='ts',ex='tl',side=-1)),('[숏]점수4',dict(en='s',ex='b',side=-1))]:L.append(line(n,pool(D,**k)))
    for en,nm in(('tl','삼각형'),('b','점수4'),('sb','점수5')):
        for h in(5,20):L.append(line(f'{nm} {h}봉 보유',pool(D,en=en,ex=None,hold=h)))
    for en,nm in(('tl','삼각형'),('b','점수4')):
        for tp in(1.,2.,3.):
            R=[]
            for t,(A,I) in D.items():
                z=run(A,I,en=en,ex=None,slp=A['l']-0.0*A['c'],tp=tp,ok=A.get('ok'))
                if len(z):z['tk']=t;z['t']=A['t'][z.e.values];z['b']=base(A,z,1);R.append(z)
            L.append(line(f'{nm} 신호봉저가손절 1:{tp:.0f}',pd.concat(R,ignore_index=True)))
    show(L)
if __name__=='__main__':
    if POOL: tests(D)
    else:
        for t in D: print('=====',t,str(D[t][0]['t'][0])[:10],str(D[t][0]['t'][-1])[:10]);tests({t:D[t]})
