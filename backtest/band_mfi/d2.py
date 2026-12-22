import pickle
from d1 import *
from multiprocessing import Pool
P=pickle.load(open('/home/user/band/d.pkl','rb'));[P.pop(k,None) for k in('CPWR','EP','PARA')];ix=pd.read_pickle('/home/user/band/ix.pkl')
def work(k):
    p=P[k];iv=ix.reindex(p['t']).ffill().values;ro=[];rq=[];etf=k in ETFS;n=len(p['c'])
    def rec(o,i,j0=None,ep=None):
        for ex in EX:
            for s in ST:
                if ex[0]=='d' and s:continue
                z=run(p,i,s,ex,i0=j0,ep=ep);kk=f'{ex}_{int(s*100)}';o[kk]=z[0]-COST
                if s==0:o['xs_'+ex]=(z[0]-(iv[z[1]]/iv[i if j0 is None else i-1]-1));o['hd_'+ex]=z[1]-i
                if kk=='half_0':o['mae'],o['mfe']=z[3],z[4]
        return o
    ev=events(p,30.,5.);lo=lag(np.fmax(p['bl'],p['el']))
    for e,i,i0 in [('T0',a,b) for q,a,b in ev if q=='T']+ev:
        if not etf and not(p['mem'][i] and p['dv'][i]>2e7):continue
        c=p['c'];ro.append(rec(dict(tk=k,e=e,i=i,t=p['t'][i+1],rsi=p['rsi'][i],mfi=p['mfi'][i],dv=p['dv'][i],a244=c[i-1]>p['s244'][i-1] if i>244 else np.nan,dist=c[i]/p['m'][i]-1,bb=p['l'][i]<=p['bl'][i-1],env=p['l'][i]<=p['el'][i-1],wait=i-i0,etf=etf,t244=p['s244'][i],c=c[i]),i,*((i,min(p['o'][i],lo[i])) if e=='T0' else ())))
    s=max(30,int(np.searchsorted(p['t'],np.datetime64('2010-01-01'))))
    for i in range(s+sum(map(ord,k))%10,n-2,10):
        if etf or (p['mem'][i] and p['dv'][i]>2e7):rq.append(rec(dict(tk=k,i=i,dv=p['dv'][i],a244=p['c'][i-1]>p['s244'][i-1] if i>244 else np.nan,t=p['t'][i+1],etf=etf),i))
    return ro,rq
if __name__=='__main__':
    with Pool(4) as pl:z=pl.map(work,list(P),chunksize=8)
    E=pd.DataFrame([x for a,_ in z for x in a]);Q=pd.DataFrame([x for _,b in z for x in b]);E.to_pickle('/home/user/band/ev_d.pkl');Q.to_pickle('/home/user/band/base_d.pkl')
    E=E[~E.etf];Q=Q[~Q.etf];print(E.tk.nunique(),E.t.min(),E.t.max())
    for ex in EX:
        print('==',ex);show([dict(e=e,**st(E[E.e==e][ex+'_0']),xs=E[E.e==e]['xs_'+ex].mean()*100,hd=E[E.e==e]['hd_'+ex].mean()) for e in('T0','T','R','RM','XM','M','NB')]+[dict(e='아무때',**st(Q[ex+'_0']),xs=Q['xs_'+ex].mean()*100)])
    for e in('T0','R'):
        print('손절',e);show([dict(ex=ex,s=s,**st(E[E.e==e][f'{ex}_{int(s*100)}'])) for ex in('m10','half','up') for s in ST])
