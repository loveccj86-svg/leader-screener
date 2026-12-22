import sys,json; sys.path.insert(0,'../w2'); from pack import b64; from dj3 import *
R=pickle.load(open('dj_p.pkl','rb'))['도지 전액·저점/선 이탈']; L=[]; dn=lambda t:int((t-pd.Timestamp('1970-01-01')).days)
for t in sorted(R,key=lambda t:t['d']):
    e=t['e'];c=t['c'];x=G[c];k,q=t['k'],t['q'];n=len(x['c']); a=max(0,min(e['k'],k)-60); b=min(n-1,max(k+80,min(q+15,k+140))); s=slice(a,b+1); C=np.round(x['c'][s]).astype(int);O=np.round(x['o'][s]).astype(int);H=np.round(x['h'][s]).astype(int);Lo=np.round(x['l'][s]).astype(int); d=np.array([dn(v) for v in x['ix'][s]])
    df=lambda v:np.diff(v,prepend=0).tolist(); z=brk(c,e['k']); bi=z[1]-a if z and a<=z[1]<=b else -1; ln=np.log(line(e,np.array([a,b]))); dd=dead(c)
    f=lambda y:(round((x['c'][min(k+244*y,n-1)]/x['c'][k]-1)*100,1) if k+244*y<n or dd else None)
    L.append([v.item() if hasattr(v,"item") else v for v in [c,t['n'],k-a,q-a,e['k']-a,bi,round(float(x['c'][k])),round(float(x['l'][k])),round(float(x['c'][k]*(1+t['r'])/(1-FEE))),round(t['r']*100,1),t['ne'],t['w'],str(x['ix'][q])[:10],float(ln[0]),float(ln[1]),q-k,f(1),f(3),[df(d),df(C),(O-C).tolist(),(H-np.maximum(O,C)).clip(0).tolist(),(np.minimum(O,C)-Lo).clip(0).tolist()]]])
T=open('galdj.html').read(); lwc=open('/home/user/lw/package/dist/lightweight-charts.standalone.production.js').read().replace('</script','<\\/script')
h=T.replace('__LWC__',lwc).replace('__DATA__',b64(dict(u='kr',L=L))).replace('__MK__','국내'); open('gal_dj.html','w').write(h); print(len(L),len(h)/1e6)
