# 재점검판 차트 모아보기: 24시간 240분봉 기준 통과·금지 자리 (기존 갤러리는 그대로 두고 새로 만든다)
import os,gal
from gal import *
from h24 import O
E=pd.read_pickle('ev24_30.pkl');E=E[(E.dv>2e7)&E.tk.isin(DP)&(E.mem|(E.tk=='ONDS'))]
CM=CM.replace('한 번 밴드에 닿으면 종가가 20일선 위로 돌아올 때까지를 한 묶음으로 보고 단계마다 첫 자리만 셉니다.','최근 5거래일 안에 일봉 밴드 하단에 닿은 종목만 봅니다. MFI가 새로 급락할 때마다 한 자리로 셉니다.').replace('다음 60분봉 시가','다음 첫 정규장 60분봉 시가')
G=[('PASS','통과 (RSI가 먼저 30 이하, 그다음 MFI 10 미만)','통과','원작자가 "매수 포인트"라고 한 자리. 24시간 240분봉에서 MFI(14)가 10 아래로 새로 떨어진 봉에 RSI(14)가 이미 30 이하. '),
   ('BAN','금지 자리 (MFI 10 미만인데 RSI 30 초과)','금지','원작자가 "사지 않는다"고 한 자리. MFI가 10 아래로 새로 떨어진 봉에 RSI가 아직 30 위. '),
   ('ONDS','온다스 예시 (원작자 캡처 종목)','온다스','원작자가 차트에 X와 O를 그린 온다스(ONDS)의 통과·금지 자리 전부. S&P 500 밖 종목이라 다른 통계에는 넣지 않았습니다. ')]
S0=STRIP.replace('240분봉 <b','24시간 240분봉 <b');gal.STRIP=S0
def year(Y):
    cards=[]
    for r in E[(E.t.dt.year==Y)&E.e.isin(['PASS','BAN'])].itertuples():
        p=P[r.tk];w=O[r.tk];'x0' in p or ctx(p);z=run(p,0,0,'up',r.i0,r.ep);op=z[2]==0;d=str(r.t.date());v=lambda k:PC(getattr(r,k));q=DP[r.tk]
        j=next(x for x in np.flatnonzero(w['i0']==r.i0) if w['mfi'][x]<10<=w['mfi'][x-1] and abs(w['rsi'][x]-r.rsi)<1e-9)
        sc=q['c'][min(len(q['c'])-1,int(np.searchsorted(q['t'],np.datetime64(d))))]/p['D']['c'][p['di'][r.i0]]
        a=max(60,j-60);b=min(len(w['rsi']),j+31)
        c=dict(tk=r.tk,g='ONDS' if r.tk=='ONDS' else r.e,d=d,x=None if op else str(p['t'][z[1]].astype('datetime64[D]')),r=None if op else round(z[0]-COST,5),hold=int((z[1]-r.i0)/7+.5),side=1,ln=['s20','bl','bu','el','s244'],lbl=['통과' if r.e=='PASS' else '금지',f'RSI {r.rsi:.1f}',f'MFI {r.mfi:.1f}'],
          meta=[f'진입가 {fp(r.ep)}','볼린저 상단 닿음' if z[2]==2 else '60거래일 지나 종가 매도' if z[2]==4 else '보유 중',f'최대 평가손 {PC(z[3])}',f'−5% 손절이면 {v("up_5")}',f'20일선 매도면 {v("mid_0")}']+([f'5일 안 최고 {PC(r.hi5)}'] if r.hi5==r.hi5 else []),mk=[],pl=[[round(r.ep*sc,2),'진입가']],
          rs=[int(round(x)) for x in w['rsi'][a:b]],mf=[int(round(x)) for x in w['mfi'][a:b]],k0=j-a)
        if op:c['now']=round(z[0]-COST,5)
        cards.append(c)
    s=st(Q[Q.y==Y].up_0);base=dict(ALL=dict(pf=s['pf'],exp=s['exp']/100,win=s['win']/100));have={c['g'] for c in cards}
    gr=[dict(id=a,name=b,short=c,logic=d_+(CM if a!='ONDS' else CM.split('종목만 봅니다.')[1])+' 비교 칸 = S&P 500 종목을 아무 때나 사서 같은 규칙으로 판 결과.',base=base) for a,b,c,d_ in G if a in have]
    write(FN[Y],f'밴드매매 3단 체크 재점검 · {Y}년','원작자 앱과 같은 24시간 240분봉(하루 6개)으로 다시 계산한 자리 전부입니다. 카드 아래 띠에서 RSI와 MFI가 내려온 순서를 볼 수 있습니다.',gr,cards,'미국 대형주 밴드매매를 24시간 240분봉 RSI·MFI로 다시 검증한 백테스트 차트 모아보기. 연도별로 통과 자리와 금지 자리를 카드로 보여 준다.','gal_band24',' 다른 화면: '+' · '.join(f'<a href="{f}">{y}년</a>' for y,f in FN.items() if y!=Y))
if __name__=='__main__':
    os.makedirs('g24/art',exist_ok=True);os.system('cp lwc.js g24/')
    os.chdir('g24')
    from multiprocessing import Pool
    with Pool(3) as pl:pl.map(year,list(FN))
