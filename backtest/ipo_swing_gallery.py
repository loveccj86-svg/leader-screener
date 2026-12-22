"""ipo_swing → 차트 모아보기 (공통 틀, 방지침 10차). 로직 E / B / G15(꼬리 회전)."""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import lh_ladder2 as L
import ipo_swing as W
from lh_ladder_gallery import TPL, LWC, sig

S = W.S
ev = pd.read_csv(L.B / "results_ipo/ipo_crash_events.csv", dtype={"code": str}); ev = ev[(ev.surge >= 0.3) & ev.hit]
OPEN0 = dict(zip(ev.code + "_" + ev.peak_date, ev.open0)); LIST = dict(zip(ev.code + "_" + ev.peak_date, ev.list_date))
LOGIC = {
    "E": "고점 대비 −55%~−65% 10개 지정가 같은 금액 분할매수 → 평단 +10%·+25%에 1/3씩 지정가 익절, 나머지는 1차 익절 뒤 최고가 −20% 종가 트레일 → 고점 −70% 종가 이탈 시 전량 손절(같은 날 겹치면 손절 우선). 최대 2년.",
    "B": "같은 10분할 매수 → 평단 +20% 지정가 전량 매도, 손절 없음(안 닿으면 2년 뒤 정리).",
    "G15": "꼬리 회전: 10칸(−55~−65%) 각자 체결가 +15% 지정가 매도(윗꼬리로 닿아도 체결) → 팔린 칸은 다음날부터 같은 자리에 다시 매수 대기. 산 날 같은 칸 매도 안 함. 고점 −70% 종가 이탈 시 전량 손절·종료, 최대 2년.",
}
NAME = {"E": "E 1/3씩 익절+트레일+손절", "B": "B +20% 전량", "G15": "G15 꼬리 회전 +15%"}


def main(path):
    groups = [dict(id=k, name="국내 신규상장 급등주 · " + NAME[k], short=k, logic=LOGIC[k], base={}) for k in ("E", "B", "G15")]
    cards, series, nm, tv = [], {}, {}, {}
    for e in S:
        k0 = e["key"]; o0 = OPEN0[k0]; pk = e["peak"]
        runs = {"E": L.sim(e, **L.STR["E"][1], log=True), "B": L.sim(e, **L.STR["B"][1], log=True), "G15": W.grid(e, g=0.15, log=True)}
        runs = {k: v for k, v in runs.items() if v is not None}
        if not runs:
            continue
        X = e["S"]; d = X["d"]; n = len(d)
        f0 = min(r["i_first"] for r in runs.values()); x1 = max(r["i_exit"] for r in runs.values())
        a = max(0, min(f0, e["i_pk"]) - 530); b = min(n - 1, max(x1, f0 + 252) + 25)
        o, h, l, c = (X[z][a:b + 1] for z in ("o", "h", "l", "c"))
        h = np.maximum(h, np.maximum(o, c)); l = np.minimum(l, np.minimum(o, c))
        series[k0] = dict(t=[str(z)[:10] for z in d[a:b + 1]], o=[sig(z) for z in o], h=[sig(z) for z in h], l=[sig(z) for z in l], c=[sig(z) for z in c], v=[int(z) for z in X["v"][a:b + 1]])
        nm[k0] = f"{e['name']} ({e['tk']})"; tv[k0] = e["tv"]
        up = pk * 0.5 >= o0
        ab = W.above200(e, f0)
        for sk, r in runs.items():
            mk = [[LIST[k0], "belowBar", "circle", "#7048e8", "상장 " + LIST[k0][2:].replace("-", ".")],
                  [e["peak_d"], "aboveBar", "square", "#111", "고점 " + e["peak_d"][2:].replace("-", ".")],
                  [e["e_d"], "aboveBar", "circle", "#868e96", "−50% " + e["e_d"][2:].replace("-", ".")]]
            for (i, how, p) in r["mk"]:
                ds = str(d[i])[:10]
                if how.startswith("B"):
                    mk.append([ds, "belowBar", "arrowUp", "#f08c00", f"{how[1:]}{'칸' if sk == 'G15' else '차'}"])
                elif how.startswith("S"):
                    mk.append([ds, "aboveBar", "arrowDown", "#d6271c", f"{how[1:]}칸 +15%"])
                elif how.startswith("T"):
                    mk.append([ds, "aboveBar", "arrowDown", "#d6271c", "1/3 익절" if sk == "E" else "전량 익절"])
                elif how == "손절":
                    mk.append([ds, "aboveBar", "square", "#1c6fd1", "✕ 손절"])
                elif how in ("트레일", "정리"):
                    mk.append([ds, "aboveBar", "arrowDown", "#e8590c", how])
            if sk == "G15":
                ret = r["pnl"] / 10; lbl = [f"매수 {r['nb']}번·매도 {r['ns']}번", f"꼬리 체결 {r['wick']}번", r["out"]]
            else:
                ret = W.plan_ret(r); lbl = [f"{r['nfill']}/10차 체결", r["out"]]
            lbl += ["−50%가 첫날 시가 " + ("위" if up else "아래"), "지수 200일선 " + ("위" if ab else "아래")]
            live = r["out"] == "진행중"
            cd = dict(tk=k0, g=sk, d=str(d[r["i_first"]])[:10], x=None if live else str(d[r["i_exit"]])[:10], ln=["e20", "e60"], side=1, s0=e["peak_d"],
                      hold=int(r["i_exit"] - r["i_first"]), lbl=lbl,
                      meta=[f"상장 {LIST[k0]} 첫날 시가 {o0:,.0f}", f"고점 {e['peak_d']} {pk:,.0f}", f"−50% {pk * 0.5:,.0f} (첫날 시가 대비 {pk * 0.5 / o0 * 100 - 100:+.0f}%)", "수익률 = 계획 금액(10칸) 대비"],
                      mk=mk, pl=[[o0, "상장 첫날 시가"], [pk * 0.5, "−50%"], [pk * 0.45, "−55% 1차"], [pk * 0.35, "−65% 10차"]] + ([[pk * 0.30, "−70% 손절"]] if sk != "B" else []))
            if live:
                cd["r"] = None; cd["now"] = round(float(ret), 5)
            else:
                cd["r"] = round(float(ret), 5)
            cards.append(cd)
    for g in groups:
        rs = [c for c in cards if c["g"] == g["id"] and c["r"] is not None]
        H = int(max(5, np.median([c["hold"] for c in rs])))
        bb = []
        for e in S:
            cc = e["S"]["c"]; a = max(0, e["i0"] - 504); b = min(len(cc) - H - 1, e["i0"] + 504)
            if b > a:
                bb += list(cc[a + H:b + H] / cc[a:b] - 1 - L.COST)
        bb = np.array(bb); w = bb[bb > 0].sum(); lo = -bb[bb <= 0].sum()
        g["base"] = {"ALL": dict(pf=round(float(w / lo), 3), exp=round(float(bb.mean()), 5), win=round(float((bb > 0).mean()), 3))}
        g["logic"] += f" 비교 = 같은 종목 신호 앞뒤 2년 안 아무 날 사서 {H}거래일 보유."
    data = json.dumps(dict(groups=groups, cards=cards, series=series, nm=nm, tv=tv), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    T = open(TPL, encoding="utf-8").read()
    T = T.replace("const TKS=Object.keys(SER);", "const TKS=[];\nfor(const k in SER){const S=SER[k];if(!S.e20){S.e20=ema0(S.c,20);S.e60=ema0(S.c,60);}}")
    T = T.replace("const G=DATA.groups,", "const ema0=(a,n)=>{const k=2/(n+1);let e=null;return a.map(v=>e=e==null?v:v*k+e*(1-k));};\nconst G=DATA.groups,")
    leg = ('<span><b class="mk" style="background:#7048e8">상장</b>상장일</span><span><b class="mk" style="background:#111">고점</b>고점</span><span><b class="mk" style="background:#868e96">−50%</b>−50% 첫 터치</span>'
           '<span><b class="mk" style="background:#f08c00">n차/n칸</b>매수 체결</span><span><b class="mk" style="background:#d6271c">익절</b>지정가 익절(꼬리 포함)</span>'
           '<span><b class="mk" style="background:#e8590c">트레일/정리</b>남은 물량 청산</span><span><b class="mk" style="background:#1c6fd1">✕</b>−70% 손절</span><span>점선 = 상장 첫날 시가 / −50% / −55% / −65% / −70%</span>')
    intro = ("Jin 질문: “급등 신규상장주가 반토막 난 뒤 −55~−65% 10분할 매수하면서 중간중간 윗꼬리로 크게 찌르는 걸 먹을 수 있나” + “−50% 지점이 상장 첫날 시가 위일 때와 아래일 때 승률 비교”. "
             "카드 1장 = 실제 진입 1건(47건 전부). 수익률은 계획 금액(10칸) 대비. 카드 아래 꼬리표로 ‘첫날 시가 위/아래’, ‘지수 200일선 위/아래’를 봅니다.")
    T = (T.replace("/*TITLE*/", "급등 신규상장주 반토막 꼬리 회전 — 국내").replace("/*H1*/", "급등 신규상장주 반토막 −55~−65% 10분할 · 꼬리 회전 비교 (국내 2015~)")
         .replace("/*SEARCH*/", "").replace("/*INTRO*/", intro).replace("/*LEGEND*/", leg).replace("/*KEY*/", "gal_ipo_swing_20261222"))
    T = T.replace("/*LWC*/", open(LWC, encoding="utf-8").read()).replace("/*DATA*/", data)
    open(path, "w", encoding="utf-8").write(T)
    print(path, round(len(T.encode()) / 1e6, 2), "MB", len(cards), "cards")


if __name__ == "__main__":
    main(sys.argv[1])
