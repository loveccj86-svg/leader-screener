import sys,json,numpy as np,pandas as pd; sys.path.insert(0,'../w2'); from pack import *; from bt import *
R=pd.read_pickle(f'{MK}_저점장중_추세선2+.pkl').sort_values('e'); U=pd.read_csv('../us/universe.csv',keep_default_na=False).drop_duplicates('symbol').set_index('symbol')['name'].to_dict() if MK=='us' else {}
import re
nm=lambda s:re.sub(r'\s*(Class [A-C]\b.*|Common (Stock|Shares?).*|Ordinary Shares?.*|American Depositary.*|Capital Stock.*)','',str(s),flags=re.I).strip(' ,')
S={};L=[]; dd=lambda t:int((pd.Timestamp(t)-pd.Timestamp('1970-01-01')).days)
for q in R.itertuples():
    m=M[q.c]
    if q.c not in S:
        mn=m.Low.min(); k=(0 if mn>=1000 else 1) if MK=='kr' else (2 if mn>=20 else 3 if mn>=2 else 4); f=m.dropna(subset=['Close']); S[q.c]=dict(k=k,n=(NM.get(q.c) or nm(U.get(q.c,'')) or q.c),M=enc(f,k,min(dd(f.index[-1]),dd('2026-12-22'))))
    i,s,b=q.ln; w=W[q.c].index; j1=min(int(m.index.searchsorted(q.x)),len(m)-1); mt=int(m.index.searchsorted(q.touch))
    # 추세선을 월봉 두 점(시작, 돌파월)으로 옮김
    a=int(m.index.searchsorted(w[i])); wz=int(w.searchsorted(m.index[q.mi])); L.append([q.c,q.mi,j1,mt,round(q.ep,4),round(q.st,4),round(q.xp,4),round(q.r*100,1),round(q.mfe*100),int(q.ne),q.why,str(q.x)[:10] if q.why!='보유' else '2026-12-22',a,float(b),float(b+s*(wz-i)),round(q.yrs,1)])
J=dict(u=MK,S=S,L=L); T=open('gal.html').read(); lwc=open('/home/user/lw/package/dist/lightweight-charts.standalone.production.js').read().replace('</script','<\\/script')
h=T.replace('__LWC__',lwc).replace('__DATA__',b64(J)).replace('__MK__','국내' if MK=='kr' else '미국'); open(f'gal_{MK}.html','w').write(h); print(len(L),len(h)/1e6)
