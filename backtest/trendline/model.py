# 손절 분석·승률 범위·부트스트랩·조건별·켈리·아무 돌파와 달력 수익 차이
import sys,numpy as np,pandas as pd; from bt import *
rng=np.random.default_rng(1); R=pd.read_pickle(f'{MK}_저점장중_추세선2+.pkl'); r=R.r.values; w=r>0; n=len(r); pf=lambda v:v[v>0].sum()/max(-v[v<=0].sum(),1e-9)
b=rng.beta(1+w.sum(),1+n-w.sum(),100000); print('승률 90%',np.quantile(b,[.05,.95]).round(3)); B=rng.choice(r,(10000,n)).mean(1); print('평균 하위5%',np.quantile(B,.05).round(3),'음수확률',(B<0).mean()); T10=rng.choice(r,(20000,10)).mean(1); print('10건 동일금액 평균: 손실확률',(T10<0).mean().round(2),'하위5%',np.quantile(T10,.05).round(3),'중앙',np.median(T10).round(3))
g,l=r[w],-r[~w]; p=w.mean(); k=p-(1-p)/(g.mean()/l.mean()); print('켈리',k.round(3),'손절폭 평균/중앙',R.risk.mean().round(3),R.risk.median().round(3),'상위10%(건) 이익 비중',(np.sort(g)[::-1][:int(n*.1)].sum()/g.sum()).round(2),'이긴 거래 보유년',R.yrs[w].mean().round(1),'진',R.yrs[~w].mean().round(2),'이긴 평균',g.mean().round(2),'진 평균',-l.mean().round(3))
print('이긴/진 최대낙폭',R.mae[w].quantile([.5,.1]).round(3).tolist(),R.mae[~w].quantile([.5,.1]).round(3).tolist())
def show(t,G): print(t,[(str(k),len(v),f"승{(v>0).mean()*100:.0f} PF{pf(v.values):.2f} 평균{v.mean()*100:.0f} 중앙{v.median()*100:.0f}") for k,v in G])
show('닿은 횟수',R.groupby(pd.cut(R['ne'],[1,2,3,9])).r); show('손절폭',R.groupby(pd.cut(-R.risk,[0,.08,.12,.18,.25,1])).r); show('닿고 돌파까지 개월',R.groupby(pd.cut((R.e-R.touch).dt.days/30.4,[-2,3,6,12,30])).r)
ix=I[I.tk==dict(kr='^KS11',us='^GSPC')[MK]].set_index('date').Close.resample('ME').last(); up=(ix>ix.rolling(10).mean()); show('지수 10개월선 위',R.groupby(R.e.map(up)).r); show('시기',R.groupby(pd.cut(R.e.dt.year,[1990,2000,2008,2015,2019,2022,2026])).r)
# 손절폭별: 돌파월 저점 대신 고정 비율
for c in(.08,.12,.15,.2,.25,.3,.4):
    o=[]
    for q in R.itertuples():
        x=W[q.c]; k0=int(x.index.searchsorted(q.e,side='right')); L=x.Low.values[k0:]; s=q.ep*(1-c); z=np.flatnonzero(L<s); o.append((min(s,x.Open.values[k0+z[0]]) if len(z) else x.Close.iloc[-1])/q.ep*(1-FEE)-1)
    o=np.array(o); print(f'고정 −{c:.0%}: 승{(o>0).mean()*100:.0f} PF{pf(o):.2f} 평균{o.mean()*100:.0f}% 2건제외 {pf(np.sort(o)[:-2]):.2f}')
A={k:cal(pd.read_pickle(f'{MK}_{k}.pkl'))[0] for k in('저점장중_추세선2+','저점장중_아무 돌파','20월선이탈_추세선2+','보유만_추세선2+','바로_2')}; A['지수']=ix.pct_change(); A['같은비중전체']=univ()[0]; Z=pd.DataFrame(A).loc[START+pd.DateOffset(years=1):].dropna(); print(Z.index[0].date(),len(Z)); q=(1+Z).cumprod()
print(pd.DataFrame(dict(연복리=q.iloc[-1]**(12/len(q))*100-100,낙폭=(q/q.cummax()-1).min()*100,샤프=Z.mean()/Z.std()*12**.5)).round(2)); h=len(Z)//2; print('전반/후반 연복리',[((1+x).prod()**(12/len(x))*100-100).round(1).to_dict() for x in(Z[:h],Z[h:])])
for o in list(A)[1:]:
    d=(np.log1p(Z.iloc[:,0])-np.log1p(Z[o])).values; m=len(d)//12; s=np.array([np.concatenate([d[i:i+12] for i in rng.integers(0,len(d)-12,m)]).mean()*12 for _ in range(4000)]); print('저점장중(추세선) −',o,(d.mean()*12*100).round(2),'%p',np.quantile(s*100,[.05,.95]).round(1))
# 달리는 종목 되돌림: 최고 평가익 대비 남긴 몫
z=R[R.mfe>1]; print('2배 넘게 간 거래',len(z),'최고 평가익 대비 실현 비율 중앙',(z.r/z.mfe).median().round(2),'그중 손실로 끝남',(z.r<0).sum(), '| +50% 넘게 갔다 손실',((R.mfe>.5)&(R.r<0)).sum(),(R.mfe>.5).sum())
