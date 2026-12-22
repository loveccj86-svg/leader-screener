import numpy as np,pandas as pd,json,gzip,base64
ep=lambda ix:((pd.DatetimeIndex(ix)-pd.Timestamp('1970-01-01')).days).tolist()
def enc(f,k,last):   # 종가 차분 + 시가·고가·저가 차이(정수)
    f=f.copy(); q=[np.round(f[c].values.astype(float)*10**k).astype(np.int64) for c in('Open','High','Low','Close')]; o,h,l,c=q
    h=np.maximum(h,np.maximum(o,c)); l=np.minimum(l,np.minimum(o,c)); d=ep(f.index); d[-1]=last
    df=lambda a:[int(a[0])]+np.diff(a).astype(int).tolist()
    return [df(np.array(d)),df(c),(o-c).tolist(),(h-np.maximum(o,c)).tolist(),(np.minimum(o,c)-l).tolist()]
def pack(R,get,mkt,last):
    L=[]; last=(pd.Timestamp(last)-pd.Timestamp('1970-01-01')).days
    for r in R.to_dict('records'):
        d,w,m=get(r['code']); mn=min(w.Low.min(),m.Low.min()); k=(0 if mn>=1000 else 1) if mkt=='kr' else (2 if mn>=20 else 3 if mn>=2 else 4)
        L.append(dict(c=r['code'],n=r['name'],mk=r['mk'],u=mkt,mc=float(r['mcs']),k=k,D=enc(d,k,last),W=enc(w,k,last),M=enc(m,k,last),i=int(r['i']),s=float(r['s']),b=float(r['b']),g=round(r['g']*100,1),now=round(r['now']*100,1),lo=round(r['minc']*100,1),era=int(r['era']),E=[int(x) for x in r['E']],yrs=round(r['yrs'],1),lp=float(r['lp']),px=float(r['px']),dd=round(r['dd']*100)))
    return L
def b64(L): return base64.b64encode(gzip.compress(json.dumps(L,ensure_ascii=False,separators=(',',':')).encode(),9)).decode()
