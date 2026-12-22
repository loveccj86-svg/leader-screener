"""차트 모아보기: 수직 낙하 신규상장주 −85% 단타 (상장폐지 포함 marcap 표본, ipo_mc_events.py 먼저)."""
import json, sys
import numpy as np
from ipo_v85b import touches, COST
TPL = "/mnt/project-files/backtest/renew/gallery_template.html"; LWC = "/home/user/lhpage/lwc.js"
def sig(v): return None if v != v else float(f"{v:.5g}")
G = {"A7": dict(name="추천: 60일 넘게 → +7%/20일", tp=0.07, H=20, sel=lambda q: q > 60),
     "B10": dict(name="60일 넘게 → +10%/10일", tp=0.10, H=10, sel=lambda q: q > 60),
     "X7": dict(name="비교: 60일 안 빠른 추락 → +7%/20일", tp=0.07, H=20, sel=lambda q: q <= 60)}
LOGIC = {"A7": "수직 낙하(고점→−50% 5거래일 안 또는 고점의 30%+ 하루 장대 음봉) 신규상장주가 고점 대비 −85%에 처음 닿은 날(그 전 고점 갱신 없음), 고점부터 60거래일 넘게 걸린 것만 −85% 가격 지정가 매수(시가가 더 낮으면 시가) → +7% 지정가 전량 매도(산 날은 안 팖) → 20거래일 안 못 닿으면 20일째 종가 정리. 손절 없음.",
         "B10": "A와 같은 종목, +10% 지정가 → 10거래일 안 못 닿으면 10일째 종가 정리.",
         "X7": "고점→−85%가 60거래일 안에 온 빠른 추락(거르는 쪽). 매매 방법은 추천과 같음."}
def sim(S, j, P, tp, H):
    o, h, c, d = S["o"], S["h"], S["c"], S["d"]; n = len(c); p = min(P, o[j])
    for i in range(j + 1, min(n, j + H + 1)):
        if h[i] >= p * (1 + tp): return p, i, max(p * (1 + tp), o[i]) / p - 1 - COST, "익절"
    if j + H < n: return p, j + H, c[j + H] / p - 1 - COST, "정리"
    if d[-1] < "2026-12-10": return p, n - 1, c[-1] / p - 1 - COST, "상장폐지"
    return p, n - 1, c[-1] / p - 1 - COST, "진행중"
def main(path):
    T = [t for t in touches(0.85) if t[0]["vert"]]
    cards, series, nm, tv = [], {}, {}, {}; groups = []
    for gk, g in G.items():
        groups.append(dict(id=gk, name=g["name"], short=gk, logic=LOGIC[gk], base={}))
    for e, j, P in T:
        S = e["S"]; d = S["d"]; n = len(d); q = j - e["i_pk"]; k0 = e["tk"] + "_" + d[j]; pk = e["peak"]
        a = max(0, e["i_pk"] - 120); b = min(n - 1, j + 140)
        o, h, l, c = (S[z][a:b + 1] for z in "ohlc")
        series[k0] = dict(t=list(d[a:b + 1]), o=[sig(z) for z in o], h=[sig(z) for z in h], l=[sig(z) for z in l], c=[sig(z) for z in c], v=[0] * (b - a + 1))
        nm[k0] = f"{e['name']} ({e['tk']})"; tv[k0] = "KRX:" + e["tk"]
        hit = e["hit"]; big = max((S["o"][i] - S["c"][i]) / pk for i in range(e["i_pk"], hit + 1))
        for gk, g in G.items():
            if not g["sel"](q): continue
            p, x, r, how = sim(S, j, P, g["tp"], g["H"]); live = how == "진행중"
            lab = f"+{g['tp']*100:.0f}% 익절" if how == "익절" else f"{g['H']}일 정리" if how == "정리" else how
            mk = [[d[0], "belowBar", "circle", "#7048e8", "상장 " + d[0][2:].replace("-", ".")] if a == 0 else None,
                  [d[e["i_pk"]], "aboveBar", "square", "#111", "고점"], [d[hit], "aboveBar", "circle", "#868e96", "−50%"],
                  [d[j], "belowBar", "arrowUp", "#f08c00", "−85% 매수"]]
            if not live: mk.append([d[x], "aboveBar", "arrowDown", "#d6271c" if how == "익절" else "#e8590c", lab])
            cd = dict(tk=k0, g=gk, d=d[j], x=None if live else d[x], ln=["e20", "e60"], side=1, s0=d[e["i_pk"]], hold=int(x - j),
                      lbl=[lab, f"고점→−85% {q}거래일", f"고점→−50% {hit - e['i_pk']}일", f"최대 음봉 고점의 {big*100:.0f}%", f"상장 후 {j/21:.0f}개월", "상장폐지 종목" if e["delist"] else "상장 유지"],
                      meta=[f"상장 {e['list_d']}", f"고점 {d[e['i_pk']]} {pk:,.0f}", f"매수 {d[j]} {p:,.0f} (고점 −85%)", f"{'청산' if not live else '현재'} {d[x]} {S['c'][x] if how!='익절' else p*(1+g['tp']):,.0f}"],
                      mk=[m for m in mk if m], pl=[[pk * 0.5, "−50%"], [pk * 0.15, "−85% 매수"], [p * (1 + g["tp"]), f"+{g['tp']*100:.0f}% 익절"]])
            cd["r"] = None if live else round(float(r), 5)
            if live: cd["now"] = round(float(r), 5)
            cards.append(cd)
    for g in groups:
        H = G[g["id"]]["H"]; bb = []
        for e, j, P in T:
            cc = e["S"]["c"]; a = max(0, j - 250); b = min(len(cc) - H - 1, j + 250)
            if b > a: bb += list(cc[a + H:b + H] / cc[a:b] - 1 - COST)
        bb = np.array(bb); w = bb[bb > 0].sum(); lo = -bb[bb <= 0].sum()
        g["base"] = {"ALL": dict(pf=round(float(w / lo), 3), exp=round(float(bb.mean()), 5), win=round(float((bb > 0).mean()), 3))}
        g["logic"] += f" 비교 = 같은 종목 매수일 앞뒤 1년 안 아무 날 사서 {H}거래일 보유."
    data = json.dumps(dict(groups=groups, cards=cards, series=series, nm=nm, tv=tv), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    Tp = open(TPL, encoding="utf-8").read()
    Tp = Tp.replace("const TKS=Object.keys(SER);", "const TKS=[];\nfor(const k in SER){const S=SER[k];if(!S.e20){S.e20=ema0(S.c,20);S.e60=ema0(S.c,60);}}")
    Tp = Tp.replace("const G=DATA.groups,", "const ema0=(a,n)=>{const k=2/(n+1);let e=null;return a.map(v=>e=e==null?v:v*k+e*(1-k));};\nconst G=DATA.groups,")
    leg = ('<span><b class="mk" style="background:#7048e8">상장</b>상장일</span><span><b class="mk" style="background:#111">고점</b>고점</span><span><b class="mk" style="background:#868e96">−50%</b>−50% 첫 터치</span>'
           '<span><b class="mk" style="background:#f08c00">매수</b>−85% 지정가 매수</span><span><b class="mk" style="background:#d6271c">익절</b>지정가 익절</span><span><b class="mk" style="background:#e8590c">정리</b>기간 끝 종가 정리</span>'
           '<span>점선 = −50% / −85% 매수가 / 익절가</span>')
    intro = ("Jin 12/22 20:37~20:50: “수직 낙하 신규 상장주 중 최고점 대비 −85% 빠진 것… 단기 반등… 윗꼬리 찌르는 것도 포함… 조금 더 다듬어 봐”. "
             "국내 2005~2026-12-21 신규상장 전부(상장폐지 포함). 카드 1장 = 실제 매수 1건(전부). 결과는 한 번에 산 금액 대비, 거래비용 0.23% 뺌.")
    Tp = (Tp.replace("/*TITLE*/", "수직 낙하 신규상장주 −85% 단타").replace("/*H1*/", "수직 낙하 신규상장주 · 고점 −85% 지정가 단타 (국내 2005~, 상장폐지 포함)")
          .replace("/*SEARCH*/", "").replace("/*INTRO*/", intro).replace("/*LEGEND*/", leg).replace("/*KEY*/", "gal_ipo_v85_20261222"))
    Tp = Tp.replace("/*LWC*/", open(LWC, encoding="utf-8").read()).replace("/*DATA*/", data)
    open(path, "w", encoding="utf-8").write(Tp); print(path, round(len(Tp.encode()) / 1e6, 2), "MB", len(cards), "cards", {g: sum(c["g"] == g for c in cards) for g in G})
if __name__ == "__main__":
    main(sys.argv[1])
