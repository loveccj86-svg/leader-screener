import sys,pickle;sys.path.insert(0,'/home/user/tv')
from eng import *
w=sys.argv[1];O=globals()[w]()
D={k:(A,ind(*[A[q] for q in 'ohlcv'])) for k,A in O.items()}
pickle.dump(D,open(f'/home/user/tv/{w}.pkl','wb'),4);print(w,len(D),{q:int(sum(I[q].sum() for _,I in D.values())) for q in('tl','ts','b','s','sb','ss')})
