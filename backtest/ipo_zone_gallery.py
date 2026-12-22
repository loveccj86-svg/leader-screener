"""추천 R(+7% 전량·40일 시간 정리·고점 −75% 손절) 차트 모아보기 — 핵심 급등 신규상장주. 로직 R / R+C2 / E(12/21)."""
import json, sys
from pathlib import Path
import numpy as np
import ipo_cond as Q, ipo_broad as BR
from ipo_broad_run import feats
from ipo_rec import REC
from ipo_zone import lvls
TPL = "/mnt/project-files/backtest/renew/gallery_template.html"; LWC = "/home/user/lhpage/lwc.js"
COST = Q.COST
def sig(v): return None if v != v else float(f"{v:.5g}")
LOGIC0 = {"R": "추천: 고점 −55%~−65% 10개 지정가 같은 금액 분할매수 → 평단 +7% 지정가 전량 매도(산 날은 안 팖) → 첫 매수 뒤 40거래일 안에 못 닿으면 40일째 종가 정리 → 고점 −75% 종가 이탈 시 손절. 최대 2년.",
         "RC2": "R과 같고, −50% 닿은 뒤 첫 매수 전까지 그 사이 최저가 대비 종가 +10% 이상 반등이 이미 나온 종목은 매매 안 함(C2).",
         "E": "12/21 전략(산 날 익절 금지로 고침): 평단 +10%·+25%에 1/3씩 익절, 나머지 −20% 트레일, 고점 −70% 종가 손절."}
EXIT = " → 평단 +7% 지정가 전량(산 날은 안 팖) → 첫 매수 뒤 40거래일 안 못 닿으면 40일째 종가 정리 → 고점 −75% 종가 손절. 매수는 −50% 첫 터치일부터 지정가."
LOGIC = {"Z55": "새 정의(Jin 12/22): 고점 −55% 첫 도달 가격부터 그 가격 기준 −10%까지(고점 −55~−59.5%) 10분할" + EXIT,
         "Z50": "새 정의: 고점 −50% 첫 도달 가격부터 그 가격 −10%까지(고점 −50~−55%) 10분할" + EXIT,
         "OLD": "기존: 고점 대비 −55%~−65% 10분할" + EXIT}
NAME = {"Z55": "−55%부터 −10% 10분할", "Z50": "−50%부터 −10% 10분할", "OLD": "기존 고점 −55~−65%"}
ZK = {"Z55": "Z55_10", "Z50": "Z50_10", "OLD": "OLD55_65"}
KW = {k: dict(REC, lv=lvls(z)) for k, z in ZK.items()}
def main(path):
    groups = [dict(id=k, name="급등 신규상장주 · " + NAME[k], short=k, logic=LOGIC[k], base={}) for k in KW]
    cards, series, nm, tv = [], {}, {}, {}
    evs = [e for e in BR.EV if e["core"]]
    for e in evs:
        f = feats(e) or dict(rb_c=np.nan, d_list_first=e["i0"], below_ll=False)
        runs = {k: Q.sim2(e, **kw, start=e["i0"] - 1, log=True) for k, kw in KW.items()}
        runs = {k: v for k, v in runs.items() if v}
        X = e["S"]; d = X["d"]; n = len(d); k0 = e["key"]; pk = e["peak"]; L0 = X["l"][0]
        f0 = min(r["i_first"] for r in runs.values()); x1 = max(r["i_exit"] for r in runs.values())
        a = 0 if f0 < 530 else f0 - 530; b = min(n - 1, max(x1, f0 + 252) + 25)
        o, h, l, c = (X[z][a:b + 1] for z in "ohlc"); h = np.maximum(h, np.maximum(o, c)); l = np.minimum(l, np.minimum(o, c))
        series[k0] = dict(t=list(d[a:b + 1]), o=[sig(z) for z in o], h=[sig(z) for z in h], l=[sig(z) for z in l], c=[sig(z) for z in c], v=[int(z) for z in X["v"][a:b + 1]])
        nm[k0] = f"{e['name']} ({e['tk']})"; tv[k0] = "KRX:" + e["tk"]
        mon = f["d_list_first"] / 21
        for sk, r in runs.items():
            mk = [[d[0], "belowBar", "circle", "#7048e8", "상장 " + d[0][2:].replace("-", ".")], [e["peak_d"], "aboveBar", "square", "#111", "고점 " + e["peak_d"][2:].replace("-", ".")],
                  [e["e_d"], "aboveBar", "circle", "#868e96", "−50% " + e["e_d"][2:].replace("-", ".")]]
            for (i, how, p) in r["mk"]:
                ds = d[i]
                if how.startswith("B"):
                    q = int(how[1:]); mk.append([ds, "belowBar", "arrowUp", "#f08c00", f"{q}차"]) if q > 1 else None
                elif how.startswith("T"): mk.append([ds, "aboveBar", "arrowDown", "#d6271c", "+7% 익절"])
                elif how == "손절": mk.append([ds, "aboveBar", "square", "#1c6fd1", "✕ 손절"])
                elif how in ("시간", "트레일", "만기"): mk.append([ds, "aboveBar", "arrowDown", "#e8590c", "40일 정리" if how == "시간" else how])
            live = r["out"] == "진행중"
            lbl = [f"{r['nfill']}/10차 체결", r["out"], "이미 반등(C2) " + ("—" if f["rb_c"] != f["rb_c"] else "없음" if f["rb_c"] < 0.10 else f"+{f['rb_c']*100:.0f}%"), f"상장 후 {mon:.0f}개월", "상장일 저가 " + ("아래 매수" if f["below_ll"] else "위 매수")]
            cd = dict(tk=k0, g=sk, d=d[r["i_first"]], x=None if live else d[r["i_exit"]], ln=["e20", "e60"], side=1, s0=e["peak_d"], hold=int(r["i_exit"] - r["i_first"]), lbl=lbl,
                      meta=[f"상장 {d[0]} 시가 {X['o'][0]:,.0f} · 저가 {L0:,.0f}", f"고점 {e['peak_d']} {pk:,.0f}", f"투입 대비 {r['inv']*100:+.1f}%", "결과 = 계획 금액(10칸) 대비"],
                      mk=mk, pl=[[L0, "상장일 저가"], [pk * 0.5, "−50%"], [pk * KW[sk]["lv"][0], "1차"], [pk * KW[sk]["lv"][-1], "10차"], [pk * 0.25, "−75% 손절"]])
            cd["r" if not live else "now"] = round(float(r["plan"]), 5)
            if live: cd["r"] = None
            cards.append(cd)
    for g in groups:
        rs = [c for c in cards if c["g"] == g["id"] and c["r"] is not None]; H = int(max(5, np.median([c["hold"] for c in rs]))); bb = []
        for e in evs:
            cc = e["S"]["c"]; a = max(0, e["i0"] - 504); b = min(len(cc) - H - 1, e["i0"] + 504)
            if b > a: bb += list(cc[a + H:b + H] / cc[a:b] - 1 - COST)
        bb = np.array(bb); w = bb[bb > 0].sum(); lo = -bb[bb <= 0].sum()
        g["base"] = {"ALL": dict(pf=round(float(w / lo), 3), exp=round(float(bb.mean()), 5), win=round(float((bb > 0).mean()), 3))}
        g["logic"] += f" 비교 = 같은 종목 신호 앞뒤 2년 안 아무 날 사서 {H}거래일 보유."
    data = json.dumps(dict(groups=groups, cards=cards, series=series, nm=nm, tv=tv), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    T = open(TPL, encoding="utf-8").read()
    T = T.replace("const TKS=Object.keys(SER);", "const TKS=[];\nfor(const k in SER){const S=SER[k];if(!S.e20){S.e20=ema0(S.c,20);S.e60=ema0(S.c,60);}}")
    T = T.replace("const G=DATA.groups,", "const ema0=(a,n)=>{const k=2/(n+1);let e=null;return a.map(v=>e=e==null?v:v*k+e*(1-k));};\nconst G=DATA.groups,")
    leg = ('<span><b class="mk" style="background:#7048e8">상장</b>상장일</span><span><b class="mk" style="background:#111">고점</b>고점</span><span><b class="mk" style="background:#868e96">−50%</b>−50% 첫 터치</span>'
           '<span><b class="mk" style="background:#f08c00">n차</b>분할매수</span><span><b class="mk" style="background:#d6271c">익절</b>지정가 익절</span><span><b class="mk" style="background:#e8590c">40일 정리</b>시간 정리·트레일</span>'
           '<span><b class="mk" style="background:#1c6fd1">✕</b>손절</span><span>점선 = 상장일 저가 / −50% / 1차 / 10차 / −75% 손절</span>')
    intro = ("Jin 12/22 16:56: “고점 대비 −50% 혹은 −55%가 발생한 시점부터 하단으로 총 −10% 정도 분할 매수, 고점 최고점 대비가 아니고”. "
             "카드 1장 = 급등 신규상장주 실제 진입 1건(전부). 결과는 계획 금액(10칸) 대비, 카드 안에 투입 대비도 표시. 꼬리표로 C2(이미 반등)·상장 후 개월·상장일 저가 위/아래를 봅니다.")
    T = (T.replace("/*TITLE*/", "급등 신규상장주 반토막 — 매수 구간 비교").replace("/*H1*/", "급등 신규상장주 반토막 · 매수 구간 비교(−55%부터 −10% / −50%부터 −10% / 기존) · 청산 +7%·40일·−75% (국내 2015~)")
         .replace("/*SEARCH*/", "").replace("/*INTRO*/", intro).replace("/*LEGEND*/", leg).replace("/*KEY*/", "gal_ipo_zone_20261222"))
    T = T.replace("/*LWC*/", open(LWC, encoding="utf-8").read()).replace("/*DATA*/", data)
    open(path, "w", encoding="utf-8").write(T); print(path, round(len(T.encode()) / 1e6, 2), "MB", len(cards), "cards")
if __name__ == "__main__":
    main(sys.argv[1])
