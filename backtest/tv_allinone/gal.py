# 차트 모아보기: 삼각형·점수4 매수 자리 전부 (일봉 7개 / 4시간봉 2개)
import sys,os,pickle,re,json
sys.path.insert(0,'/mnt/project-files/backtest/renew')
import common as C
from eng import *
from an import base
import an as AN
NM={'QQQ':'QQQ','SPY':'SPY','SOXX':'SOXX(반도체)','^IXIC':'나스닥 지수','^KS11':'코스피','^KQ11':'코스닥','BTC-USD':'비트코인','BTCUSDT':'비트코인 4시간','ETHUSDT':'이더리움 4시간'}
TV={'QQQ':'NASDAQ:QQQ','SPY':'AMEX:SPY','SOXX':'NASDAQ:SOXX','^IXIC':'NASDAQ:IXIC','^KS11':'KRX:KOSPI','^KQ11':'KRX:KOSDAQ','BTC-USD':'BITSTAMP:BTCUSD','BTCUSDT':'BINANCE:BTCUSDT','ETHUSDT':'BINANCE:ETHUSDT'}
C.NM.update(NM);C.TV.update(TV)
OUT='/home/user/tv/out/';os.makedirs(OUT,exist_ok=True)
RU=[('tl','ts','삼각형 매수 → 매도 삼각형','삼각형','화면의 초록 삼각형(상승 전환)이 뜬 봉이 끝나면 다음 봉 시가에 매수하고, 빨간 삼각형(하락 전환)이 뜨면 다음 봉 시가에 매도.'),
    ('b','s','알림 점수 4점 매수 → 4점 매도','점수 4점','지표의 상승 알림(6점 만점에 4점 이상)이 온 다음 봉 시가에 매수, 하락 알림(4점 이상)이 온 다음 봉 시가에 매도. 이 알림은 화면에 표시되지 않고 알림으로만 옴.')]
def build(S,h4,fn,title,intro):
    fmt=(lambda t:(pd.Timestamp(t)+pd.Timedelta(hours=9)).strftime('%Y-%m-%d %H:%M')) if h4 else (lambda t:str(pd.Timestamp(t))[:10])
    cards=[];ser={};bs={r[0]:{} for r in RU};al={r[0]:[] for r in RU};G0={}
    for t,(A,I) in S.items():
        n=len(A['c']);T=[fmt(x) for x in A['t']]
        x=dict(t=T,**{k:[round(float(v),2) for v in A[k]] for k in 'ohlc'},v=[int(v) for v in A['v']])
        for k,a in(('e7','e7'),('e20','e20'),('bu','bu'),('bl','bl')):x[k]=[None if v!=v else round(float(v),2) for v in I[a]]
        ser[t]=x
        for en,ex,_,_,_ in RU:
            z=run(A,I,en,ex);b=base(A,z,1);al[en].append(b);bs[en][t]=dict(exp=float(np.mean(b)),pf=float(C.stats(b)['pf']))
            o=A['o'];h=(z.x-z.e).clip(lower=1).values;PF=[];rg=np.random.default_rng(1)
            for _i in range(500):
                s=(60+rg.random(len(h))*(n-61-h)).astype(int);q=o[s+h]/o[s]-1-COST;PF.append(q[q>0].sum()/max(-q[q<=0].sum(),1e-9))
            bs[en][t]['pf']=float(np.median(PF));G0.setdefault(en,[]).append((o,h,n))
            for r in z.itertuples():
                op=r.why==0;c=dict(tk=t,g=en,d=T[r.e],x=None if op else T[r.x],ln=['e7','e20','bu','bl'],r=None if op else round(r.r,5),hold=int(r.x-r.e),side=1,lbl=[f'점수 {int(I["bs"][r.i])}/6'],
                    meta=[f'신호 {T[r.i]}',f'ADX {I["adx"][r.i]:.0f}',f'RSI {I["rsi"][r.i]:.0f}',f'거래량 평소의 {I["rv"][r.i]:.1f}배',f'보유 중 최대 낙폭 {r.mae*100:.1f}%'],mk=[],pl=[[round(float(r.ep),2),'매수가']],s0=T[r.i])
                if op:c['now']=round(r.r,5)
                cards.append(c)
    for en in al:
        PF=[];rg=np.random.default_rng(2)
        for _i in range(300):
            q=np.concatenate([(lambda s:o[s+h]/o[s]-1-COST)((60+rg.random(len(h))*(n-61-h)).astype(int)) for o,h,n in G0[en]]);PF.append(q[q>0].sum()/-q[q<=0].sum())
        bs[en]['ALL']=dict(exp=float(np.concatenate(al[en]).mean()),pf=float(np.median(PF)));print(en,bs[en])
    G=[dict(id=en,name=nm,short=sh,logic=lg,base=dict(bs[en])) for en,ex,nm,sh,lg in RU]
    data=json.dumps(dict(groups=G,cards=cards,series=ser,nm={k:NM[k] for k in S},tv={k:TV[k] for k in S}),ensure_ascii=False,separators=(',',':'))
    assert 'NaN' not in data
    h=open(C.TEMPLATE_PATH,encoding='utf-8').read()
    def rp(a,b,n=1):
        nonlocal h
        assert a in h,a;h=h.replace(a,b) if n==0 else h.replace(a,b,n)
    ln="e7:['7 EMA','#0284c7',0],bu:['볼린저 상단','#9ab8f5',0],bl:['볼린저 하단','#9ab8f5',0],"
    rp('const LN={','const LN={'+ln);rp('const LNW={','const LNW={'+ln);rp('const LNM={','const LNM={'+ln)
    rp("W.w5=ema(W.c,5);W.e5=W.w5;","W.w5=ema(W.c,5);W.e5=W.w5;W.e7=ema(W.c,7);");rp("W.m5=ema(W.c,5);","W.m5=ema(W.c,5);W.e7=ema(W.c,7);")
    rp('비교: 아무 날 같은 보유','비교: 아무 때나 사서 같은 기간 보유');rp("'전체 지수'","'전체'")
    if h4:
        rp("const kd=s=>{if(!s)return'—';const [y,m,d]=s.split('-');return `${y}년 ${+m}월 ${+d}일`;};","const TM=s=>Date.parse(s.replace(' ','T')+':00Z')/1000,TS=v=>typeof v==='number'?new Date(v*1000).toISOString().slice(0,16).replace('T',' '):v;const kd=s=>{if(!s)return'—';s=TS(s);const [y,m,d]=s.slice(0,10).split('-');return `${y}년 ${+m}월 ${+d}일 ${s.slice(11,13)}시`;};")
        rp("const kdS=s=>{if(!s)return'—';const [y,m,d]=s.split('-');return `${y.slice(2)}.${m}.${d}`;};","const kdS=s=>{if(!s)return'—';s=TS(s);const [y,m,d]=s.slice(0,10).split('-');return `${y.slice(2)}.${m}.${d} ${s.slice(11,13)}시`;};")
        rp("const tickF=(t,type)=>{const d=typeof t==='string'?t:`${t.year}-${String(t.month).padStart(2,'0')}-${String(t.day).padStart(2,'0')}`;","const tickF=(t,type)=>{if(type>2)return TS(t).slice(11,13)+'시';const d=TS(t).slice(0,10);")
        rp("timeFormatter:t=>kd(typeof t==='string'?t:`${t.year}-${String(t.month).padStart(2,'0')}-${String(t.day).padStart(2,'0')}`)","timeFormatter:t=>kd(t)")
        i=h.index('function mkChart');j=h.index('function chartAct');s=h[i:j].replace('time:t,','time:TM(t),').replace('time:t}','time:TM(t)}');h=h[:i]+s+h[j:]
        rp("(new Date(bars[i2].time)-new Date(bars[i1].time))/864e5","(bars[i2].time-bars[i1].time)/86400")
        rp("[['d','일봉'],['w','주봉'],['m','월봉']]","[['d','4시간봉']]")
        rp("{m3:63,m6:126,y1:252,y2:504}","{m3:540,m6:1080,y1:2190,y2:4380}");rp("ie-(M?120:W?160:504)","ie-(M?120:W?160:4380)");rp("ie+(W?80:252)","ie+(W?80:2190)")
        rp('거래일','봉',0)
    h=h.replace('/*TITLE*/',title).replace('/*H1*/',title).replace('/*SEARCH*/','').replace('/*INTRO*/',intro).replace('/*LEGEND*/','').replace('/*KEY*/','gal_tvaio_'+('h4' if h4 else 'd')).replace('/*LWC*/',open('lwc.js',encoding='utf-8').read()).replace('/*DATA*/',data)
    open(OUT+fn,'w',encoding='utf-8').write(h);print(fn,len(h)//1000,'KB',len(cards))
P={k:pickle.load(open(k+'.pkl','rb')) for k in('etf','crypto','idx')}
CM='지표 기본 설정 그대로, 신호 봉이 끝난 뒤 다음 봉 시가에 거래, 왕복 비용 0.23%, 손절 없음. 매수 자리를 빠짐없이 실었습니다. '
build({**{k:P['etf'][k] for k in('QQQ','SPY','SOXX')},**{k:P['idx'][k] for k in('^IXIC','^KS11','^KQ11')},'BTC-USD':P['etf']['BTC-USD']},False,'20261226_올인원지표_신호검증_일봉.html','올인원 지표 신호 검증 · 일봉',CM+'QQQ는 승률 41%, 손익비 2.71로 좋아 보이지만 아무 날 사서 같은 기간 들고 있어도 비슷하게 벌었습니다.')
build(P['crypto'],True,'20261226_올인원지표_신호검증_코인4시간봉.html','올인원 지표 신호 검증 · 코인 4시간봉',CM+'시각은 한국 시간이며 4시간봉이 시작한 때입니다. 비트코인은 2017~2021년에 좋았고 2022년부터는 아무 때나 산 것과 차이가 없습니다.')
