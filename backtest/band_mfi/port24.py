from h24 import *
import runpy,io,contextlib
with contextlib.redirect_stdout(io.StringIO()):g=runpy.run_path('h4.py')
E=pd.read_pickle('ev24_30.pkl');E=E[E.mem&(E.dv>2e7)&(E.t>='2024-03-22')].copy();E['ib']=[max(0,int(np.searchsorted(P[k]['B']['lb'],i)-1)) for k,i in zip(E.tk,E.i0)]
for k in P:
    ctx(P[k]);ctx(g['P'][k])
show([dict(n=f'{e}|{ex}|{s}',**g['port'](E[E.e==e],ex,s)) for e in('PASS',) for ex in('third','up','mid') for s in(0,.03,.05,.2)])
a=E[E.e=='PASS'];print('손절');show([dict(ex=ex,s=s,**st(a[f'{ex}_{int(s*100)}'])) for ex in('up','third') for s in ST])
w=a[a.up_0>0];print({s:round((w.mae<=-s).mean(),3) for s in ST[1:]},'10회',end=' ')
r=a.up_0.values;b=np.random.default_rng(1).choice(r,(10000,10)).sum(1);print((b<0).mean(),np.percentile(b,5).round(3));W=(r>0).mean();rr=r[r>0].mean()/-r[r<=0].mean();print('켈리',W-(1-W)/rr)
from scipy.stats import beta as BT
n=len(r);k=int((r>0).sum());print('승률',BT(k+1,n-k+1).ppf([.05,.95]).round(3),'기대값',cboot(a,'up_0'));show([dict(y=y,**st(z.up_0),xs=z.xs_up.mean()*100) for y,z in a.groupby(a.t.dt.year)])
