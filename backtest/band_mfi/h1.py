# 60분봉→240분봉 준비 + 신호 표 (최근 2년)
from core import *
def prep():
    H=raw('h');out={}
    for tk,g in H.groupby('tk',sort=True):
        if len(g)<900:continue
        o,h,l,c,v=[g[k].values.astype(float) for k in('Open','High','Low','Close','Volume')]
        t=g.t.values;day=t.astype('datetime64[D]');mn=(t-day).astype('timedelta64[m]').astype(int)
        half=(mn>=13*60+30).astype(int);key=pd.factorize(pd.Series(day).astype(str)+half.astype(str))[0]
        di=pd.factorize(day)[0];nb=key[-1]+1;nd=di[-1]+1
        fb=np.r_[0,np.flatnonzero(np.diff(key))+1];lb=np.r_[fb[1:]-1,len(c)-1]
        fd=np.r_[0,np.flatnonzero(np.diff(di))+1];ld=np.r_[fd[1:]-1,len(c)-1]
        B=dict(o=o[fb],h=np.maximum.reduceat(h,fb),l=np.minimum.reduceat(l,fb),c=c[lb],v=np.add.reduceat(v,fb),d=di[fb],lb=lb,half=half[fb])
        D=dict(o=o[fd],h=np.maximum.reduceat(h,fd),l=np.minimum.reduceat(l,fd),c=c[ld],v=np.add.reduceat(v,fd),day=day[fd])
        # 이상값(하루 ±60% 넘는 점프 = 분할 미반영 의심) 종목 제외
        j=np.abs(D['c'][1:]/D['c'][:-1]-1)
        m,bl,bu,el,eu=bands(D['c']);D.update(m=m,bl=bl,bu=bu,el=el,eu=eu,s244=sma(D['c'],244),s60=sma(D['c'],60),s200=sma(D['c'],200),dv=sma(D['c']*D['v'],20))
        B['rsi']=rsi(B['c'],14);B['mfi']=mfi(B['h'],B['l'],B['c'],B['v'],14);B['m20']=sma(B['c'],20)
        out[tk]=dict(tk=tk,t=t,o=o,h=h,l=l,c=c,v=v,di=di,key=key,B=B,D=D,bad=int((j>.6).sum()))
    return out
if __name__=='__main__':
    import pickle;P=prep();DP=pickle.load(open('/home/user/band/d.pkl','rb'))
    for k,p in P.items():
        q=DP.get(k);p['mem']=np.zeros(len(p['D']['c']),bool)
        if q is None:p['bad']=1;continue
        ix=pd.Index(q['t']);x=ix.get_indexer(p['D']['day']);ok=x>=0;p['mem'][ok]=q['mem'][x[ok]]
        rt=pd.Series(p['D']['c'][ok]/q['c'][x[ok]]);p['bad']=int((rt/rt.shift(1)-1).abs().max()>.12)  # 분할 미반영·종목 바뀜
    print(len(P),[k for k in P if P[k]['bad']],'구성종목',sum(p['mem'].any() for p in P.values()));pickle.dump(P,open('/home/user/band/h.pkl','wb'),4)
