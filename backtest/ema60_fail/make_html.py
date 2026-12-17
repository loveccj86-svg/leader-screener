import json, sys, pandas as pd
sys.argv = ['x', '/home/user/leader-screener/backtest/results_idx/idx_daily.csv', '/tmp/null.json']
exec(open('/home/user/w/fail.py').read().split('res = {}')[0])
R = json.load(open('/home/user/w/res.json'))
AP = json.load(open('/home/user/w/approach.json'))
lwc = open('/tmp/lwc/package/dist/lightweight-charts.standalone.production.js').read()
NM = {'^IXIC': '나스닥 종합', '^GSPC': 'S&P 500', '^SOX': '필라델피아 반도체(SOX)'}
import math
nn=lambda x: x is None or (isinstance(x,float) and math.isnan(x))
P = lambda x, dp=1: '—' if nn(x) else f"{x*100:+.{dp}f}%"
Q = lambda x: '—' if nn(x) else f"{x*100:.0f}%"
data = {}
for tk in NM:
    df = prep(tk); df = df[df.index >= R[tk]['start']]
    ev = [dict(t=r['ddate'], f=0 if r['rec'] else 1) for r in R[tk]['events5']]
    data[tk] = dict(d=[str(x.date()) for x in df.index], c=[round(v, 2) for v in df.c], e=[round(v, 2) for v in df.e], ev=ev)

def table(tk):
    T = R[tk]; b = T['base']
    rows = [f"<tr class=base><td>아무 날 (비교 기준)</td><td>—</td><td>{P(b['r20'])}</td><td>{P(b['r60'])}</td><td>{Q(b['w60'])}</td><td>{Q(b['p10_60'])}</td><td>—</td><td>—</td><td>—</td></tr>"]
    def row(lbl, s, cls=''):
        return f"<tr{cls}><td>{lbl}</td><td>{s['n']}</td><td>{P(s['r20'])}</td><td>{P(s['r60'])}</td><td>{Q(s['w60'])}</td><td>{Q(s['p10_60'])}</td><td>{Q(s['big20'])}</td><td>{Q(s['esneg60'])}</td><td>{s['back_med']:.0f}일</td></tr>"
    rows.append(row('5일 안에 종가 회복', T['K']['5']['ok']))
    for K in ('3', '5', '10'):
        rows.append(row(f'{K}일 지나도 미회복', T['K'][K]['fail'], ' class=hi' if K != '3' else ''))
    return ''.join(rows)

def strat_rows(tk):
    T = R[tk]; bh = T['K']['5']['strat']['bh']
    o = f"<tr class=base><td>그냥 보유</td><td>{P(bh['cagr'])}</td><td>{P(bh['mdd'],0)}</td><td>100%</td><td>0</td></tr>"
    for K in ('3', '5', '10'):
        s = T['K'][K]['strat']
        o += f"<tr><td>{K}일째도 아래면 팔고, 종가 회복하면 산다</td><td>{P(s['cagr'])}</td><td>{P(s['mdd'],0)}</td><td>{Q(s['inmkt'])}</td><td>{s['trades']}</td></tr>"
    return o

def ap_row(tk):
    A = pd.DataFrame(AP[tk]); f = A[~A.rec10]
    return f"<tr><td>{NM[tk]}</td><td>{len(A)}</td><td>{Q(A.rec10.mean())}</td><td>{P(A.r60.mean())}</td><td>{Q((A.dd60<=-.1).mean())}</td><td>{len(f)}</td><td>{P(f.r60.mean())}</td></tr>"

def ev_list(tk):
    rs = [r for r in R[tk]['events5'] if not r['rec']]
    return ''.join(f"<tr><td>{r['date']}</td><td>{P(r['ddist'])}</td><td>{P(r['r20'])}</td><td>{P(r['r60'])}</td><td>{P(r['dd60'])}</td><td>{P(r['low_to_back'])}</td><td>{'진행 중' if nn(r['back']) else str(int(r['back']))+'일'}</td></tr>" for r in rs)

secs = ''
for tk in NM:
    T = R[tk]; k5 = T['K']['5']
    secs += f'''<section><h2>{NM[tk]} <small>{T['start'][:4]}~{T['end']}</small></h2>
<div class=scroll><table><thead><tr><th>이탈 후</th><th>건수</th><th>20일 수익</th><th>60일 수익</th><th>60일 플러스</th><th>60일 안 −10% 더 빠짐</th><th>회복 전 −20% 넘게 빠짐</th><th>60일 뒤 60EMA 아직 하락</th><th>다시 회복까지 중앙값</th></tr></thead><tbody>{table(tk)}</tbody></table></div>
<details><summary>5일 지나도 회복 못 한 {k5['fail']['n']}건 전체 보기</summary><div class=scroll><table><thead><tr><th>이탈일</th><th>5일째 60EMA와 거리</th><th>20일 수익</th><th>60일 수익</th><th>60일 최대낙폭</th><th>회복 전까지 최저</th><th>다시 회복까지</th></tr></thead><tbody>{ev_list(tk)}</tbody></table></div></details>
<details><summary>"팔고 기다렸다 다시 사기" 성과</summary><div class=scroll><table><thead><tr><th>규칙</th><th>연 수익</th><th>최대낙폭</th><th>보유 비율</th><th>매매</th></tr></thead><tbody>{strat_rows(tk)}</tbody></table></div></details></section>'''

N = {tk: R[tk]['now'] for tk in NM}
html = f'''<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>60일 EMA 이탈 후 미회복 검증</title>
<meta name="claude:search" content="나스닥·S&P500·필라델피아 반도체 지수가 60일 지수이동평균을 종가로 이탈한 뒤 며칠 안에 회복하지 못했을 때 하락 추세로 이어졌는지 1990년부터 검증한 백테스트. 미회복 사례와 회복 사례 비교표, 이탈 지점 차트.">
<link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@700&family=Noto+Sans+KR:wght@400;700&display=swap" rel="stylesheet">
<style>
:root{{color-scheme:light dark;--bg:light-dark(#fff,#0f1714);--ink:light-dark(#14201c,#e7efe9);--mut:light-dark(#5a6a64,#9fb0a8);--line:light-dark(#dde5e1,#25332e);--g:#00463c;--lime:#e6f5c8;--cor:#ff6f59;--hi:light-dark(#fff1ee,#2e1c19);--base:light-dark(#f1f5f3,#18231f)}}
*{{box-sizing:border-box;min-width:0}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 "Noto Sans KR",system-ui,sans-serif;overflow-x:clip}}
.scroll{{overflow-x:auto}}
header{{background:var(--g);color:#fff;padding:28px 16px 22px}}
.w{{max-width:1240px;margin:0 auto;padding:0 16px}}
h1{{font:700 clamp(24px,4vw,40px)/1.15 "Inter Tight","Noto Sans KR",sans-serif;margin:0 0 10px;color:#fff}}
header p{{margin:0;color:var(--lime);max-width:72ch}}
.figs{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));margin-top:20px;border-top:1px solid #ffffff40}}
.figs div{{padding:12px 12px 4px 0}}.figs b{{display:block;font:700 28px/1.1 "Inter Tight",sans-serif;color:#fff}}.figs b.c{{color:var(--cor)}}.figs span{{font-size:13px;color:var(--lime)}}
.chartbox{{background:var(--g);padding:0 0 18px}}
#c1{{height:min(58vh,540px);background:#fff;border-radius:4px}}
.tabs{{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 10px}}
button{{font:inherit;font-size:14px;min-height:40px;padding:6px 14px;border-radius:20px;border:1px solid #ffffff60;background:transparent;color:#fff;cursor:pointer}}
button.on{{background:var(--lime);color:var(--g);border-color:var(--lime);font-weight:700}}
button:focus-visible{{outline:3px solid var(--cor);outline-offset:2px}}
.leg{{font-size:13px;color:var(--lime);margin-top:8px}}
h2{{font:700 26px/1.2 "Inter Tight","Noto Sans KR",sans-serif;margin:44px 0 8px}}h2 small{{font-size:15px;color:var(--mut);font-weight:400}}
section p{{max-width:75ch}}
table{{border-collapse:collapse;width:100%;font-size:14px;margin:10px 0}}
th,td{{padding:7px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}}
th{{font-size:13px;color:var(--mut);font-weight:700;vertical-align:bottom;white-space:normal}}
td:first-child,th:first-child{{text-align:left}}
tr.hi td{{background:var(--hi)}}tr.base td{{background:var(--base);font-weight:700}}
details{{margin:8px 0}}summary{{cursor:pointer;color:var(--mut);min-height:32px}}
.conc{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:18px;margin:18px 0}}
.conc div{{border-top:4px solid var(--g);padding-top:10px}}.conc div.r{{border-color:var(--cor)}}
.conc h3{{margin:0 0 4px;font-size:17px}}
footer{{margin:50px 0 0;padding:20px 0 40px;border-top:1px solid var(--line);font-size:13px;color:var(--mut)}}
ul{{padding-left:20px}}li{{margin:4px 0}}
</style></head><body>
<header><div class=w>
<h1>60일선 이탈 뒤 며칠 안에 못 올라오면, 나스닥·반도체는 큰 하락 위험이 2~5배. S&P 500은 아니었다</h1>
<p>1990년~2026년 12월 17일(SOX는 1994년~). 종가가 60일 EMA 아래로 내려간 날부터 5거래일 안에 종가로 다시 올라오지 못한 경우와 올라온 경우를 비교했습니다. 평균 수익은 크게 다르지 않았고, 차이는 "크게 빠지는 꼬리"에서 났습니다.</p>
<div class=figs>
<div><b class=c>45% vs 24%</b><span>나스닥: 판단일 뒤 60일 안에 −10% 더 빠진 비율 (미회복 vs 회복)</span></div>
<div><b class=c>5 / 7</b><span>나스닥 1990년 이후 −20%급 하락 7번 중 5번이 이 "미회복" 단계를 거쳤음</span></div>
<div><b>+4.9%</b><span>S&P 500 미회복 뒤 60일 평균 수익 (오히려 회복 그룹 +1.1%보다 높음)</span></div>
<div><b>−2.0%</b><span>지금 나스닥 종가가 60일선 아래 거리 (10/29 이탈 후 35거래일째)</span></div>
</div></div></header>
<div class=chartbox><div class=w>
<div class=tabs id=tk><button data-k="^IXIC" class=on>나스닥</button><button data-k="^GSPC">S&amp;P 500</button><button data-k="^SOX">SOX</button></div>
<div class=tabs id=rg><button data-y=0>전체</button><button data-y=5>최근 5년</button><button data-y=1 class=on>최근 1년</button></div>
<div id=c1></div>
<div class=leg>파란선 지수 종가(로그), 검은선 60일 EMA. 빨간 ▼ = 이탈 후 5일 지나도 종가 회복 못 함(판단일에 표시), 초록 ● = 5일 안에 회복. 이탈 전 최소 10거래일은 60일선 위에 있던 경우만. 휠로 확대, 끌어서 이동.</div>
</div></div>
<main class=w>
<section><h2>결론</h2>
<div class=conc>
<div class=r><h3>나스닥·SOX: "저항 → 추세 하락" 가능성이 분명히 커진다</h3>5일 안에 못 올라오면 60일 안 −10% 추가 하락이 나스닥 45%(회복 그룹 24%), SOX 50%(27%). 회복 전 −20% 넘게 빠진 비율도 나스닥 17%(3%), SOX 19%(3%). 10일까지 못 올라오면 나스닥은 60일 평균 수익이 −1.7%로 마이너스, −10% 추가 하락 60%.</div>
<div class=r><h3>그래도 대부분은 결국 올라왔다</h3>나스닥 미회복 29번 중 60일 뒤 플러스 62%, 평균 +3.4%(아무 날 +3.3%와 같음). "못 올라왔다 = 무조건 하락 추세"는 아닙니다. 큰 하락이 이 단계를 거쳐 가는 건 맞지만, 이 단계에 들어온 것의 다수는 큰 하락이 아니었습니다.</div>
<div><h3>S&P 500은 반대였다</h3>미회복 37번 중 60일 뒤 플러스 86%, 평균 +4.9%, −10% 추가하락 14%로 회복 그룹보다 오히려 좋았습니다. 덜 출렁이는 지수라 60일선 아래에서 며칠 머무는 게 흔한 눌림이었습니다.</div>
<div><h3>"미회복 때 팔고 회복 때 다시 사기"는 손해</h3>세 지수 모두 연 수익이 그냥 보유보다 낮았습니다(나스닥 +9.6% vs +11.4%). 낙폭은 줄지만(−78% → −62%), 앞서 검증한 "각도 0° 사고 −20° 판다"(연 +11.9%, 낙폭 −40%)가 더 나았습니다.</div>
</div></section>

<section><h2>이렇게 셌습니다</h2><ul>
<li><b>이탈</b> = 최소 10거래일 60일 EMA 위에 있다가 종가가 처음 60일 EMA 아래로 내려온 날.</li>
<li><b>미회복</b> = 이탈 다음 날부터 K거래일(3·5·10일) 동안 종가가 한 번도 60일 EMA 위로 못 올라온 경우. 판단은 K일째 종가.</li>
<li>이후 수익·낙폭은 <b>판단일 종가</b> 기준. "회복 전 −20%"는 이탈일 종가에서 다시 60일선 위로 올라오기 전까지 최저가 기준.</li>
<li>장중에 60일선을 찔렀다가 종가로 밀린 경우("진짜 저항")도 따로 봤는데, 나스닥 5일 기준 9건뿐이라 결론에 쓰지 않았습니다(60일 안 −10% 추가하락 56%).</li>
</ul></section>
{secs}
<section><h2>지금 상황에 바로 대입: 오래 밑에 있다가 60일선에 처음 다가갔을 때</h2>
<p>세 지수 모두 이미 30~46거래일째 60일선 아래입니다(이탈: 나스닥 10/29, S&P 11/5, SOX 10/14). 그래서 "며칠 뒤 미회복" 단계는 이미 지났고, 지금 질문은 "<b>다시 다가온 60일선이 저항이 되느냐</b>"입니다. 60일선 아래에 20거래일 이상 있다가 종가가 처음 60일선 2% 안으로 다가온 날을 셌습니다.</p>
<div class=scroll><table><thead><tr><th>지수</th><th>건수</th><th>10일 안에 종가 회복</th><th>60일 수익</th><th>60일 안 −10%</th><th>10일 안 회복 실패</th><th>실패 건 60일 수익</th></tr></thead><tbody>{''.join(ap_row(tk) for tk in NM)}</tbody></table></div>
<p>첫 접근에서 막히기보다 뚫은 경우가 더 많았습니다(나스닥 70%, S&P 66%, SOX 95%). 지금 나스닥 −2.0%, S&P −2.7%, SOX −0.7%로 셋 다 이 접근 구간에 있습니다. 막히면(10일 안 실패) 나스닥 60일 수익 평균이 +5.4% → +0.8%로 떨어졌습니다.</p></section>

<section><h2>한계와 반증</h2><ul>
<li><b>표본이 작다.</b> 나스닥 미회복 5일 기준 29건, 10일 기준 15건. 큰 하락은 7번뿐. 확률 몇십 %는 몇 건 차이로 크게 움직입니다.</li>
<li><b>시기에 따라 다르다.</b> 나스닥 미회복 뒤 60일 수익은 2007년 이전 +1.6%, 2008년 이후 +6.4%. 다만 −10% 추가 하락 확률은 두 시기 모두 회복 그룹보다 높았습니다(39% vs 17%, 55% vs 28%).</li>
<li><b>큰 하락 중에도 잠깐 회복이 있었다.</b> 2000년 4월·2008년 8월 나스닥은 5일 안에 잠깐 60일선 위로 올라왔다가 무너졌습니다. 2022년 하락도 짧은 회복이 끼어 이 기준에 잡히지 않았습니다.</li>
<li>야후 지수 일봉(배당 제외), 거래비용 왕복 0.23%, 현금 이자 0. 지수 자체는 매매 불가.</li>
</ul></section>
<footer>스크립트: github.com/loveccj86-svg/leader-screener 브랜치 backtest-ema60 backtest/ema60_fail/ · 2026년 12월 18일 작성</footer>
</main>
<script>{lwc}</script>
<script id=dat type="application/json">{json.dumps(data, separators=(',', ':'))}</script>
<script>{{
const D=JSON.parse(document.getElementById('dat').textContent);const LC=LightweightCharts;
const el=document.getElementById('c1');
const ch=LC.createChart(el,{{width:el.clientWidth,height:el.clientHeight,layout:{{background:{{color:'#fff'}},textColor:'#333',fontSize:12}},grid:{{vertLines:{{visible:false}},horzLines:{{color:'#eee'}}}},rightPriceScale:{{mode:1}},timeScale:{{borderColor:'#ccc',minBarSpacing:0.05}},localization:{{dateFormat:'yyyy년 MM월 dd일'}}}});
const pc=ch.addLineSeries({{color:'#0a5cff',lineWidth:1,priceLineVisible:false}});
const em=ch.addLineSeries({{color:'#111',lineWidth:2,priceLineVisible:false,lastValueVisible:false}});
let cur='^IXIC',yr=1;
function range(){{const T=D[cur].d,last=T[T.length-1];if(!yr){{ch.timeScale().fitContent();return}}const from=(+last.slice(0,4)-yr)+last.slice(4);ch.timeScale().setVisibleRange({{from,to:last}})}}
function load(k){{cur=k;const S=D[k];pc.setData(S.d.map((t,i)=>({{time:t,value:S.c[i]}})));em.setData(S.d.map((t,i)=>({{time:t,value:S.e[i]}})));
 pc.setMarkers(S.ev.map(e=>e.f?{{time:e.t,position:'aboveBar',color:'#e0301e',shape:'arrowDown',size:1}}:{{time:e.t,position:'belowBar',color:'#00a05a',shape:'circle',size:0.6}}));range()}}
document.querySelectorAll('#tk button').forEach(b=>b.onclick=()=>{{document.querySelectorAll('#tk button').forEach(x=>x.classList.toggle('on',x===b));load(b.dataset.k)}});
document.querySelectorAll('#rg button').forEach(b=>b.onclick=()=>{{document.querySelectorAll('#rg button').forEach(x=>x.classList.toggle('on',x===b));yr=+b.dataset.y;range()}});
load('^IXIC');
new ResizeObserver(()=>ch.applyOptions({{width:el.clientWidth,height:el.clientHeight}})).observe(el);
}}</script></body></html>'''
open('/home/user/w/out.html', 'w').write(html)
print(len(html))
