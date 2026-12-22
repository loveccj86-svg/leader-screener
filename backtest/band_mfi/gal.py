# 차트 모아보기: 240분봉 3단 체크 자리 전부(연도별) / 주봉 밴드 자리
import sys,json,gzip,base64,pickle
sys.path.insert(0,'/mnt/project-files/backtest/renew')
from h2 import *
from common import P as PC,F2
TPL=open('/mnt/project-files/backtest/renew/gallery_template.html',encoding='utf-8').read();LWC=open('lwc.js',encoding='utf-8').read()
DP=pickle.load(open('d.pkl','rb'));E=pd.read_pickle('ev_h.pkl');E=E[~E.etf&E.mem&(E.dv>2e7)];Q=pd.read_pickle('base_h.pkl');Q=Q[~Q.etf&Q.mem&(Q.dv>2e7)];Q['y']=pd.to_datetime(Q.t).dt.year
fp=lambda v:f'{v:,.2f}'
CM='S&P 500 종목(그날 기준), 일평균 거래대금 2천만 달러 이상. 한 번 밴드에 닿으면 종가가 20일선 위로 돌아올 때까지를 한 묶음으로 보고 단계마다 첫 자리만 셉니다. 산 가격은 신호가 나온 240분봉 다음 60분봉 시가, 매도는 볼린저 상단(전날 값) 닿음, 60거래일 안에 못 가면 종가. 손절 없음, 왕복 비용 0.23%.'
G=[('RM','3단 통과 (밴드 + RSI 30 아래 + MFI 10 아래)','3단 통과','일봉 볼린저 하단이나 엔벨 −10%에 닿은 뒤, 240분봉 RSI(14)가 30 아래이면서 MFI(14)가 10 아래로 처음 내려온 봉. '),
   ('XM','금지 자리 (MFI 10 아래인데 RSI 30 이상)','금지 자리','밴드에 닿은 뒤 MFI는 10 아래로 급락했지만 RSI가 30 이상이라 자료에서 "사지 말라"고 한 봉. '),
   ('R','2단계까지 (밴드 + RSI 30 이하)','2단계 RSI','밴드에 닿은 뒤 240분봉 RSI가 처음 30 이하가 된 봉. MFI는 보지 않음. '),
   ('T','1단계만 (밴드 하단 터치)','1단계 밴드','일봉 볼린저 하단(20일, 2배)이나 엔벨 −10% 중 먼저 닿는 쪽에 닿은 240분봉. RSI·MFI는 보지 않음. ')]
JSX=r'''const DATA=JSON.parse(await new Response(new Blob([Uint8Array.from(atob(DATA_GZ),ch=>ch.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream("gzip"))).text());
{const roll=(c,n,f)=>c.map((_,i)=>i<n-1?null:f(c.slice(i-n+1,i+1)));
for(const k in DATA.series){const S=DATA.series[k];S.t=DATA.cal.slice(S.ts,S.ts+S.dc.length+1);const u=S.u,r=v=>Math.round(v*u*1e4)/1e4,n=S.dc.length+1,c=new Array(n);c[0]=S.c0;for(let i=1;i<n;i++)c[i]=c[i-1]+S.dc[i-1];
S.c=c.map(r);S.o=c.map((v,i)=>r(v+S.do[i]));S.h=c.map((v,i)=>r(v+S.dh[i]));S.l=c.map((v,i)=>r(v+S.dl[i]));S.v=null;
const ms=roll(S.c,20,a=>{const m=a.reduce((x,y)=>x+y,0)/20;return [m,Math.sqrt(a.reduce((x,y)=>x+(y-m)*(y-m),0)/20)];});
S.s20=ms.map(x=>x&&x[0]);S.bl=ms.map(x=>x&&x[0]-2*x[1]);S.bu=ms.map(x=>x&&x[0]+2*x[1]);S.el=ms.map(x=>x&&x[0]*.9);let s=0;S.s244=S.c.map((v,i)=>{s+=v;if(i>=244)s-=S.c[i-244];return i<243?null:s/244;});}}
'''
LX="s20:['20일선','#868e96',0],bl:['볼린저 하단','#2962ff',0],bu:['볼린저 상단','#9ab8f5',0],el:['엔벨 −10%','#e8590c',0],s244:['244일선','#12a150',0],"
STRIP=r'''function strip(c){if(!c.rs)return '';const W=600,H=64,n=c.rs.length,x=i=>i/(n-1)*W,y=v=>H-v/100*H,ln=(a,col)=>`<polyline fill="none" stroke="${col}" stroke-width="1.6" vector-effect="non-scaling-stroke" points="${a.map((v,i)=>x(i).toFixed(1)+','+y(v).toFixed(1)).join(' ')}"/>`,hl=(v,col)=>`<line x1="0" x2="${W}" y1="${y(v)}" y2="${y(v)}" stroke="${col}" stroke-dasharray="4 3" stroke-width="1" vector-effect="non-scaling-stroke"/>`;
 return `<div style="font-size:11px;color:var(--ink2);margin-top:4px">240분봉 <b style="color:#7048e8">RSI ${c.rs[c.k0]}</b> · <b style="color:#e8590c">MFI ${c.mf[c.k0]}</b> (세로선 = 신호 봉, 점선 = 30과 10)</div><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" style="width:100%;height:64px;display:block;border-top:1px solid var(--line2)">${hl(30,'#7048e8')}${hl(10,'#e8590c')}<line x1="${x(c.k0)}" x2="${x(c.k0)}" y1="0" y2="${H}" stroke="var(--ink3)" vector-effect="non-scaling-stroke"/>${ln(c.rs,'#7048e8')}${ln(c.mf,'#e8590c')}</svg>`;}
'''
def CN(o):
    if isinstance(o,dict):return {k:CN(v) for k,v in o.items()}
    if isinstance(o,(list,tuple)):return [CN(v) for v in o]
    if isinstance(o,(float,np.floating)):o=float(o);return None if o!=o else 999 if o==float('inf') else o
    if isinstance(o,np.integer):return int(o)
    if isinstance(o,np.bool_):return bool(o)
    return o
FN={2026:'index.html',2025:'y2025.html',2024:'y2024.html'}
def write(fn,t,intro,groups,cards,search,key,lk,weekly=False):
    span={}
    for c in cards:
        D=DP[c['tk']]['t'];i=int(np.searchsorted(D,np.datetime64(c['d'])));a,b=max(0,i-530-243 if not weekly else i-660),min(len(D)-1,max(i+275,int(np.searchsorted(D,np.datetime64(c['x']))) if c['x'] else 0));s=span.get(c['tk']);span[c['tk']]=(min(a,s[0]),max(b,s[1])) if s else (a,b)
    CAL=DP['SPY']['t'];CI={x:i for i,x in enumerate(CAL)};S={}
    for k,(a,b) in span.items():
        A=DP[k];D=A['t'][a:b+1]
        ok=np.array([x in CI for x in D]);idx=np.arange(a,b+1)[ok];ci=[CI[x] for x in A['t'][idx]]
        full=np.arange(ci[0],ci[-1]+1);pos=pd.Series(idx,index=ci).reindex(full).ffill().astype(int).values  # 빠진 날은 앞 값
        c=A['c'][pos];z=np.median(c)/1500;e=10**np.floor(np.log10(z));u=float([m*e for m in(1,2,5,10) if m*e<=z*1.0001][-1]);cq=np.round(c/u).astype(int);o=dict(u=u,ts=int(ci[0]),c0=int(cq[0]),dc=np.diff(cq).tolist())
        for n,q in(('do','o'),('dh','h'),('dl','l')):o[n]=(np.round(A[q][pos]/u).astype(int)-cq).tolist()
        S[k]=o
    gz=base64.b64encode(gzip.compress(json.dumps(CN(dict(groups=groups,cards=cards,series=S,cal=[str(x) for x in CAL],nm={k:k for k in S},tv={k:k for k in S})),ensure_ascii=False,separators=(',',':')).encode(),9)).decode();h=[TPL]
    def rp(a,b):
        assert a in h[0],a[:70];h[0]=h[0].replace(a,b,1)
    rp('<div class="grp" id="ixs"></div>','<div class="grp">종목 <select id="ixsel"></select></div>')
    rp('<script>\nconst DATA=/*DATA*/;','<script>const DATA_GZ="/*GZ*/";</script>\n<script type="module">\n'+JSX)
    for k in('const LN={','const LNW={','const LNM={'):rp(k,k+LX)
    rp("  W.w5=ema(W.c,5);W.e5=W.w5;","  {const R=W.c.map((_,i)=>i<19?null:W.c.slice(i-19,i+1)).map(a=>{if(!a)return null;const m=a.reduce((x,y)=>x+y,0)/20;return [m,Math.sqrt(a.reduce((x,y)=>x+(y-m)*(y-m),0)/20)];});W.s20=R.map(x=>x&&x[0]);W.bl=R.map(x=>x&&x[0]-2*x[1]);W.bu=R.map(x=>x&&x[0]+2*x[1]);W.el=R.map(x=>x&&x[0]*.9);}\n  W.w5=ema(W.c,5);W.e5=W.w5;")
    h[0]=h[0].replace("const LNW={"+LX,"const LNW={"+LX.replace('20일선','20주선'))
    # 진행 중 거래는 12/21 종가로 평가해 통계에 넣는다
    rp("passIx(c)&&c.r!=null).map(c=>c.r)","passIx(c)).map(c=>c.r??c.now)");h[0]=h[0].replace('아직 청산 안 됨 · 통계에서 뺌','아직 청산 안 됨 · 12월 21일 종가로 평가해 통계에 넣음')
    a=h[0].index("  chips($('#ixs')");b=h[0].index("  chips($('#gps')");h[0]=h[0][:a]+"""  {const cnt={};CARDS.forEach(c=>{if(c.g===P.g)cnt[c.tk]=(cnt[c.tk]||0)+1;});if(P.ix&&!cnt[P.ix])P.ix='';const tt=Object.keys(cnt).sort();$('#ixsel').innerHTML=`<option value="">전체 (${tt.length}종목)</option>`+tt.map(t=>`<option value="${t}">${t} (${cnt[t]})</option>`).join('');$('#ixsel').value=P.ix;}
"""+h[0][b:]
    rp("$('#sort').onchange=","$('#ixsel').onchange=e=>{P.ix=e.target.value;render();};\n$('#sort').onchange=")
    rp('function cardHtml(c){',STRIP+'function cardHtml(c){');rp('<div class="hov mono"></div></div>`','${strip(c)}<div class="hov mono"></div></div>`')
    # 카드가 많아서 화면 밖 차트는 지운다
    rp("if(e.isIntersecting&&!e.target._chart){mkChart(e.target,CARDS[+e.target.dataset.k],false);io.unobserve(e.target);}","const el=e.target;if(e.isIntersecting){if(!el._chart)mkChart(el,CARDS[+el.dataset.k],false);}else if(el._chart&&ACT!==el){const o=el._chart;MEAS.delete(o.meas);charts=charts.filter(x=>x!==o);try{o.c.remove()}catch(_){}el._chart=null;el.innerHTML='';}")
    if weekly:h[0]=h[0].replace("const def={tf:'d'","const def={tf:'w'")
    x=h[0].replace('전체 지수','전체 종목')
    for a,b in(('/*TITLE*/',t),('/*H1*/',t),('/*SEARCH*/',search),('/*INTRO*/',intro+lk),('/*LEGEND*/',''),('/*KEY*/',key),('/*LWC*/',LWC),('/*GZ*/',gz)):x=x.replace(a,b)
    open('art/'+fn,'w',encoding='utf-8').write(x);print(fn,len(cards),len(S),round(len(x.encode())/1e6,2),'MB',flush=True)
def h_year(Y):
    q=E[(E.t.dt.year==Y)&E.e.isin(['RM','XM','R','T'])&E.tk.isin(DP)];cards=[]
    for r in q.itertuples():
        p=P[r.tk];B=p['B'];ctx_ok='x0' in p or ctx(p);z=run(p,r.ib,0,'up');op=z[2]==0;xd=str(p['t'][z[1]].astype('datetime64[D]'));d=str(r.t.date());tm=pd.Timestamp(B['lb'][r.ib] and p['t'][B['lb'][r.ib]])
        v=lambda k:PC(getattr(r,k))
        c=dict(tk=r.tk,g=r.e,d=d,x=None if op else xd,r=None if op else round(z[0]-COST,5),hold=int((z[1]-r.i0)/7+.5),side=1,ln=['s20','bl','bu','el','s244'],lbl=[f'RSI {r.rsi:.1f}',f'MFI {r.mfi:.1f}',('볼린저+엔벨' if r.bb and r.env else '엔벨 −10%' if r.env else '볼린저')+' 하단']+(['244일선 '+('위' if r.a244 else '아래')] if r.a244==r.a244 else []),
          meta=[f'진입가 {fp(r.ep)}','볼린저 상단 닿음' if z[2]==2 else '60거래일 지나 종가 매도' if z[2]==4 else '보유 중',f'최대 평가손 {PC(z[3])}',f'−5% 손절이면 {v("up_5")}',f'20일선 매도면 {v("mid_0")}',f'240분 20선 이탈 매도면 {v("m20_0")}'],mk=[],pl=[[round(r.ep*DP[r.tk]['c'][min(len(DP[r.tk]['c'])-1,int(np.searchsorted(DP[r.tk]['t'],np.datetime64(d))))]/p['D']['c'][p['di'][r.i0]],2),'진입가']])
        if op:c['now']=round(z[0]-COST,5)
        if r.e in('RM','XM'):
            a=max(60,r.ib-50);b=min(len(B['c']),r.ib+21);c['rs']=[int(round(v)) for v in B['rsi'][a:b]];c['mf']=[int(round(v)) for v in B['mfi'][a:b]];c['k0']=int(r.ib-a)
        cards.append(c)
    s=st(Q[Q.y==Y].up_0);base=dict(ALL=dict(pf=s['pf'],exp=s['exp']/100,win=s['win']/100))
    gr=[dict(id=a,name=b,short=c,logic=d+CM+' 비교 칸 = 같은 종목을 아무 때나 사서 같은 규칙으로 판 결과.',base=base) for a,b,c,d in G]
    lk=' 다른 화면: '+' · '.join(f'<a href="{f}">{y}년</a>' for y,f in FN.items() if y!=Y)+' · <a href="weekly.html">주봉 밴드(대형주·지수 ETF 2010~)</a>'
    write(FN[Y],f'밴드매매 3단 체크 백테스트 · {Y}년','당근밭배추장수 자료의 매수 3단 체크(일봉 밴드 하단 → 240분봉 RSI → MFI)를 미국 대형주에 그대로 적용해 나온 자리를 하나도 빼지 않고 실었습니다. 3단 통과와 금지 자리 카드에는 240분봉 RSI·MFI 흐름을 차트 아래에 붙였습니다.',gr,cards,'미국 대형주 밴드매매 3단 체크 백테스트 차트 모아보기','gal_band3',lk)
def wk():
    W=pd.read_pickle('weekly.pkl').reset_index(drop=True);NMX={'big':(W.rk<=30),'etf':W.etf.astype(bool)};cards=[];gr=[]
    from d1 import bands as _b
    for g,nm,sh in(('big','대형주 주봉 하단 (그날 거래대금 1~30위)','대형주'),('etf','지수·섹터 ETF 주봉 하단 (SPY·QQQ·SOXX·SMH·XLK)','지수·섹터 ETF')):
        a=W[NMX[g]&(W.e=='T')];b=st(W[NMX[g]&(W.e=='B')].mid_0)
        gr.append(dict(id=g,name=nm,short=sh,base=dict(ALL=dict(pf=b['pf'],exp=b['exp']/100,win=b['win']/100)),logic='주봉 저가가 볼린저 하단(20주, 2배)이나 엔벨 −10%(20주선 기준)에 닿은 주 다음 주 시가 매수, 20주선(지난주 값)에 닿으면 전량 매도, 52주 안에 못 가면 종가. 손절 없음, 왕복 비용 0.23%. 비교 칸 = 같은 종목을 아무 주에나 사서 같은 규칙으로 판 결과.'))
        for r in a.itertuples():
            p=DP[r.tk];D=p['t'];i=int(np.searchsorted(D,np.datetime64(r.t)));i0=min(i+1,len(D)-1);hd=int(r.hd_mid)+1;op=bool(r.op_mid);w=pd.DatetimeIndex(D).to_period('W-FRI');w0=w[i0];x=np.flatnonzero(w==w0+(hd-1));xi=len(D)-1 if op or not len(x) else x[-1]
            c=dict(tk=r.tk,g=g,d=str(D[i0]),x=None if op else str(D[xi]),r=None if op else round(r.mid_0,5),hold=int(xi-i0),side=1,ln=['s20','bl','bu','el'],lbl=[f'거래대금 {int(r.rk)}위'] if r.rk==r.rk else [],meta=[f'진입가 {fp(p["o"][i0])}',f'{hd}주 보유',f'−5% 손절이면 {PC(r.mid_5)}',f'볼린저 상단 매도면 {PC(r.up_0)}'],mk=[],pl=[[round(float(p['o'][i0]),2),'진입가']])
            if op:c['now']=round(r.mid_0,5)
            cards.append(c)
    write('weekly.html','주봉 밴드 하단 백테스트 · 대형주와 지수 ETF 2010~2026','"빅테크처럼 시총이 큰 종목은 주봉 밴드만 보고 매매해도 괜찮은 타점이 나온다"는 말을 확인한 자리 전부입니다.',gr,cards,'미국 대형주·지수 ETF 주봉 밴드 하단 매수 백테스트 차트 모아보기','gal_band3w',' 다른 화면: '+' · '.join(f'<a href="{f}">3단 체크 {y}년</a>' for y,f in FN.items()),True)
if __name__=='__main__':
    import os;os.makedirs('art',exist_ok=True)
    from multiprocessing import Pool
    with Pool(4) as pl:
        a=[pl.apply_async(h_year,(y,)) for y in FN]+[pl.apply_async(wk)]
        for z in a:z.get()
