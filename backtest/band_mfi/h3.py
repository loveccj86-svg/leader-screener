# 240분봉 3단 체크: 신뢰구간, 기준값 민감도, 금지 조건, 연도별, 손절선, 베이지안, 1주 반등
import pickle
from h2 import *
from d4b import cboot
from scipy.stats import beta as BT
E=pd.read_pickle('ev_h.pkl');E=E[~E.etf&E.mem&(E.dv>2e7)];Q=pd.read_pickle('base_h.pkl');Q=Q[~Q.etf&Q.mem&(Q.dv>2e7)]
n=E.groupby('e').size().to_dict();print(n,'종목',E.tk.nunique())
print('== 기대값·초과수익 90% 범위(주 단위 묶음)')
for e in('T','R','RM','XM'):
    x=E[E.e==e];print(e,len(x),'주',x.t.dt.to_period('W').nunique(),*[(ex,'기대',round(x[ex+'_0'].mean()*100,2),cboot(x,ex+'_0'),'초과',round(x['xs_'+ex].mean()*100,2),cboot(x,'xs_'+ex)) for ex in('mid','up','m20')])
# RM 과 XM 차이, RM 과 R 차이 : 주 단위 재표본
def dboot(a,b,c,B=4000):
    W=sorted(set(a.t.dt.to_period('W'))|set(b.t.dt.to_period('W')));f=lambda d:d.dropna(subset=[c]).groupby(d.t.dt.to_period('W'))[c].agg(['sum','count']).reindex(W).fillna(0).values;A,Z=f(a),f(b);i=np.random.default_rng(0).integers(0,len(W),(B,len(W)));d=A[i,0].sum(1)/A[i,1].sum(1)-Z[i,0].sum(1)/Z[i,1].sum(1);return (a[c].mean()-b[c].mean())*100,np.nanpercentile(d*100,[5,95]).round(2),np.mean(d>0).round(3)
g={e:E[E.e==e] for e in('T','R','RM','XM')}
for a,b in(('RM','XM'),('RM','R'),('R','T')):print('차이',a,'-',b,*[(c,)+tuple(np.round(dboot(g[a],g[b],c),2) if 0 else dboot(g[a],g[b],c)) for c in('mid_0','up_0','xs_mid','xs_up')])
print('== 연도·반기');E['h']=E.t.dt.year;Q['h']=pd.to_datetime(Q.t).dt.year
show([dict(e=e,h=h,**st(x[x.h==h].up_0),xs=x[x.h==h].xs_up.mean()*100) for e,x in((k,E[E.e==k]) for k in('T','R','RM','XM')) for h in sorted(E.h.unique())]+[dict(e='아무때',h=h,**st(Q[Q.h==h].up_0)) for h in sorted(Q.h.unique())])
print('== 기준값 민감도 (RSI<a & MFI<b, 상단 매도)');IX=mktidx();R_=[]
for a in(25,30,35):
    for b in(5,10,15,20):
        v=[]
        for k,p in P.items():
            if p['bad'] or not p['mem'].any():continue
            ctx(p);iv=None
            for e,ib,_ in events(p,a,b):
                if e not in('RM','XM'):continue
                d=p['B']['d'][ib];i0=p['B']['lb'][ib]+1
                if not p['mem'][d-1] or p['D']['dv'][d-1]<2e7 or i0>=len(p['c'])-1:continue
                if iv is None:iv=IX.reindex(p['t']).ffill().values
                z=run(p,ib,0,'up');z2=run(p,ib,0,'mid');v.append((e,z[0]-COST,z[0]-(iv[z[1]]/iv[i0]-1),z2[0]-COST))
        v=pd.DataFrame(v,columns=['e','r','x','m'])
        for e in('RM','XM'):q=v[v.e==e];s_=st(q.r);R_.append(dict(rsi=a,mfi=b,e=e,n=s_.get('n'),win=s_.get('win'),pf=s_.get('pf'),exp=s_.get('exp'),xs=q.x.mean()*100,mid_pf=st(q.m).get('pf'),mid_exp=q.m.mean()*100))
show(R_)
print('== 손절: 이긴/진 거래 평가손');
for e in('T','RM'):
    x=E[(E.e==e)].dropna(subset=['half_0']);print(e,*[(nm,(x[f].mae.quantile([.05,.1,.5])*100).round(1).tolist(),round(x[f].mae.min()*100,1)) for nm,f in(('이긴',x.half_0>0),('진',x.half_0<=0))])
    for s in(3,5,8,12,20):
        w=x[x.up_0>0];print('  손절',s,'이긴 거래 중 잘리는 비율',round(((w[f'up_{s}']<0)).mean(),3))
for e in('T','R','RM','XM'):
    r=E[E.e==e].up_0.dropna();w=(r>0).sum();l=len(r)-w;q=BT(w+1,l+1);print(e,'승률',round(w/len(r)*100,1),'90%',np.round(q.ppf([.05,.95])*100,1),'>60%',round(1-q.cdf(.6),3),'>아무때',round(1-q.cdf((Q.up_0>0).mean()/(Q.up_0.notna().mean())),3))
print('== 1주(5거래일) 안 반등');
for e in('T','R','RM','XM'):
    a=[]
    for r in E[E.e==e].itertuples():
        p=P[r.tk];j=r.i0
        if j+35<len(p['c']):a.append([p['h'][j:j+35].max()/r.ep-1,p['l'][j:j+35].min()/r.ep-1])
    a=np.array(a);print(e,'5일 안 +3% 닿음',(a[:,0]>=.03).mean().round(3),'+5%',(a[:,0]>=.05).mean().round(3),'-3% 닿음',(a[:,1]<=-.03).mean().round(3),'-5%',(a[:,1]<=-.05).mean().round(3))
a=[]
for k,p in P.items():
    if p['bad']:continue
    for j in range(700,len(p['c'])-36,91):
        if p['mem'][p['di'][j]]:a.append([p['h'][j:j+35].max()/p['o'][j]-1,p['l'][j:j+35].min()/p['o'][j]-1])
a=np.array(a);print('아무때',(a[:,0]>=.03).mean().round(3),(a[:,0]>=.05).mean().round(3),(a[:,1]<=-.03).mean().round(3),(a[:,1]<=-.05).mean().round(3))
rm=E[E.e=='RM'];print('RM 몰린 날',rm.t.dt.date.value_counts().head(8).to_dict(),'상위10주 비중',(rm.t.dt.to_period('W').value_counts().head(10).sum()/len(rm)).round(2))
r=rm.up_0.dropna().values;b=np.random.default_rng(1).choice(r,(10000,10)).sum(1);print('10회 합산 손실확률',(b<0).mean(),'최악5%',np.percentile(b,[1,5]).round(3))
W=(r>0).mean();rr=r[r>0].mean()/-r[r<=0].mean();print('켈리',W-(1-W)/rr)
