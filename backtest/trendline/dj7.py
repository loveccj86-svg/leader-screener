from dj6 import *
f=lambda q:q.고점대비>-.6
w=width(.2)
rep(runp(lambda e:w(e) if flt(e,f) else None),'덜빠짐+손절폭20%이하')
def st2(e):
    if not flt(e,f): return None
    t=plan(e,dj,.2,'f'); b=brk(e['c'],e['k']); 
    return t
rep(runp(st2),'도지20%+돌파, 덜빠짐')
