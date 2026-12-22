from dj2 import *
import dj2
f=ex['저점 또는 선']; g=ex['선 −7% 종가 이탈']
for nm,x in(('저점/선',f),('선만',g)):
    o=[]
    for s in range(12):
        dj2.rng=np.random.default_rng(100+s); r=np.array([q['r'] for q in run(rand,x)]); o.append((pf(r),pf(np.sort(r)[:-2]),r.mean()*100,(r>0).mean()*100))
    o=np.array(o); print('구역 아무 날 12번',nm,'PF 중앙',np.median(o[:,0]).round(2),'범위',o[:,0].min().round(2),o[:,0].max().round(2),'2건뺀',np.median(o[:,1]).round(2),'평균',np.median(o[:,2]).round(1),'승',np.median(o[:,3]).round(0))
