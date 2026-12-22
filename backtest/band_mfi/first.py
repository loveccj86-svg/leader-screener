# 1차 매수 조건 점검: 일봉 밴드 하단 + 일봉 RSI14<35 또는 MFI14<30 (원작자 댓글). 닿은 날 종가로 확인, 다음 날 시가 매수
import pickle
from d1 import *
from d4b import cboot
P=pickle.load(open('d.pkl','rb'));ix=pd.read_pickle('ix.pkl');E=pd.read_pickle('ev_d.pkl');E=E[(E.e=='T')&~E.etf].copy()
E['r14']=[P[k]['rsi14'][i] for k,i in zip(E.tk,E.i)];E['m14']=[P[k]['mfi14'][i] for k,i in zip(E.tk,E.i)]
ok=(E.r14<35)|(E.m14<30);print('조건 맞는 비율',ok.mean().round(3),'RSI35만',(E.r14<35).mean().round(3))
# 기다렸다가 나중에 조건이 된 날
R=[]
for k,i in zip(E[~ok].tk,E[~ok].i):
    p=P[k];iv=ix.reindex(p['t'][i:i+70]).ffill().values
    for q in range(i+1,min(i+40,len(p['c'])-1)):
        if p['c'][q-1]>=p['m'][q-1]:break
        if p['rsi14'][q]<35 or p['mfi14'][q]<30:
            o=dict(tk=k,t=p['t'][q+1])
            for ex in('mid','up'):
                z=run(p,q,0,ex);o[ex+'_0']=z[0]-COST
                o[ex+'_5']=run(p,q,.05,ex)[0]-COST
            R.append(o);break
W=pd.DataFrame(R)
G=[('밴드 전체',E),('조건 맞음',E[ok]),('조건 안 맞음(그냥 삼)',E[~ok]),('안 맞아 기다렸다 삼',W),('RSI14<30',E[E.r14<30]),('RSI14 45↑',E[E.r14>=45])]
for ex in('mid','up'):
    print('==',ex);show([dict(k=k,**st(x[ex+'_0']),xs=x['xs_'+ex].mean()*100 if 'xs_'+ex in x else np.nan,s5=st(x[ex+'_5'])['pf']) for k,x in G])
a,b=E[ok],E[~ok];M=sorted(set(E.t.dt.to_period('M')))
for c in('mid_0','up_0','xs_mid','xs_up'):
    f=lambda d:d.groupby(d.t.dt.to_period('M'))[c].agg(['sum','count']).reindex(M).fillna(0).values
    A,Z=f(a),f(b);i=np.random.default_rng(0).integers(0,len(M),(4000,len(M)));d=(A[i,0].sum(1)/A[i,1].sum(1)-Z[i,0].sum(1)/Z[i,1].sum(1))*100;print(c,'차이',round((a[c].mean()-b[c].mean())*100,2),np.percentile(d,[5,95]).round(2))
