"""lh_ladder2 → 차트 모아보기 (공통 틀 renew/gallery_template.html, 방지침 10차: 정렬·열 1~6·높이·기간 2년 전~1년 뒤, 진입 전부)."""
import json
import sys
from pathlib import Path
import numpy as np
import lh_ladder2 as L

TPL = "/mnt/project-files/backtest/renew/gallery_template.html"
LWC = "/home/user/lhpage/lwc.js"
S = L.load_sets()
MN = {"US": "미국 직전 주도주", "KR": "국내 직전 주도주", "IPO": "국내 신규상장 급등주"}
LOGIC = {
    "E": "고점 대비 -55%부터 -65%까지 1.1%p 간격 10개 지정가로 같은 금액 분할매수 → 평단 +10%에 1/3, +25%에 1/3 익절, 나머지는 1차 익절 뒤 최고가 대비 -20% 종가 트레일 → 고점 대비 -70% 종가 이탈 시 전량 손절(같은 날 겹치면 손절 우선). 최대 2년.",
    "B": "같은 10분할 매수 → 평단 +20% 지정가에 전량 매도, 손절 없음(안 닿으면 2년 뒤 정리).",
    "A": "같은 10분할 매수 → 손절·익절 없이 첫 매수 뒤 2년 보유 (비교용).",
}
COL = {"T": "#d6271c", "손절": "#1c6fd1", "트레일": "#e8590c", "만기": "#8d8b84", "익절 완료": "#d6271c"}


def sig(v):
    return None if v != v else float(f"{v:.5g}")


def build(sets, path, title, h1, intro):
    groups, cards, series, nm, tv = [], [], {}, {}, {}
    for m in sets:
        for sk in ("E", "B", "A"):
            gid = f"{m}_{sk}"
            groups.append(dict(id=gid, name=f"{MN[m]} · {L.STR[sk][0]}", short=f"{ {'US':'미국','KR':'국내 주도주','IPO':'국내 신규상장'}[m]} {sk}", logic=LOGIC[sk], base={}))
        for e in S[m]:
            runs = {sk: L.sim(e, **kw, log=True) for sk, (_, kw) in L.STR.items()}
            runs = {k: v for k, v in runs.items() if v is not None}
            if not runs:
                continue
            X = e["S"]; d = X["d"]; n = len(d)
            f0 = min(r["i_first"] for r in runs.values()); x1 = max(r["i_exit"] for r in runs.values())
            a = max(0, min(f0, e["i_pk"]) - 530); b = min(n - 1, max(x1, f0 + 252) + 25)
            c = X["c"][a:b + 1]
            o = X["o"][a:b + 1] if X["o"] is not None else np.r_[c[0], c[:-1]]
            h = np.maximum(X["h"][a:b + 1], np.maximum(o, c)); l = np.minimum(X["l"][a:b + 1], np.minimum(o, c))
            k = e["key"]
            series[k] = dict(t=[str(z)[:10] for z in d[a:b + 1]], o=[sig(z) for z in o], h=[sig(z) for z in h], l=[sig(z) for z in l], c=[sig(z) for z in c],
                             v=[int(z) for z in X["v"][a:b + 1]])
            nm[k] = f"{e['name']}" + ("" if e["name"] == e["tk"] else f" ({e['tk']})")
            tv[k] = e["tv"]
            pk = e["peak"]
            for sk, r in runs.items():
                mk = [[e["peak_d"], "aboveBar", "square", "#111", "고점 " + e["peak_d"][2:].replace("-", ".")],
                      [e["e_d"], "aboveBar", "circle", "#868e96", "−50% " + e["e_d"][2:].replace("-", ".")]]
                for (i, how, p) in r["mk"]:
                    ds = str(d[i])[:10]
                    if how.startswith("B"):
                        q = int(how[1:])
                        if q > 1:
                            mk.append([ds, "belowBar", "arrowUp", "#f08c00", f"{q}차"])
                    elif how.startswith("T"):
                        mk.append([ds, "aboveBar", "arrowDown", "#d6271c", "1/3 익절" if sk == "E" else "전량 익절"])
                    elif how == "손절":
                        mk.append([ds, "aboveBar", "square", "#1c6fd1", "✕ 손절"])
                    elif how == "트레일":
                        mk.append([ds, "aboveBar", "arrowDown", "#e8590c", "트레일"])
                live = r["out"] == "진행중"
                ret = r["cout"] / r["cin"] * (1 - L.COST) - 1
                cd = dict(tk=k, g=f"{m}_{sk}", d=str(d[r["i_first"]])[:10], x=None if live else str(d[r["i_exit"]])[:10], ln=["e20", "e60"], side=1,
                          s0=e["peak_d"], hold=int(r["i_exit"] - r["i_first"]),
                          lbl=[f"{r['nfill']}/10차 체결", r["out"], e["kind"]],
                          meta=[f"고점 {e['peak_d']}", f"−50% {e['e_d']}", f"평단 고점 대비 {(r['cin'] / sum(1 / p for (_, hw, p) in r['mk'] if hw.startswith('B'))) / pk * 100 - 100:.0f}%", f"최대 반등 평단 +{r['mfe'] * 100:.0f}%", f"최대 낙폭 평단 {r['mae'] * 100:.0f}%"],
                          mk=mk, pl=[[pk * 0.5, "−50%"], [pk * 0.45, "−55% 1차"], [pk * 0.35, "−65% 10차"]] + ([[pk * 0.30, "−70% 손절"]] if sk == "E" else []))
                if live:
                    cd["r"] = None; cd["now"] = round(float(ret), 5)
                else:
                    cd["r"] = round(float(ret), 5)
                cards.append(cd)
    # 아무 날 기준 (그룹별 중앙 보유일)
    for g in groups:
        rs = [c for c in cards if c["g"] == g["id"] and c["r"] is not None]
        H = int(max(5, np.median([c["hold"] for c in rs]))) if rs else 20
        m = g["id"].split("_")[0]; bb = []
        for e in S[m]:
            cc = e["S"]["c"]; a = max(0, e["i0"] - 504); b = min(len(cc) - H - 1, e["i0"] + 504)
            if b > a:
                bb += list(cc[a + H:b + H] / cc[a:b] - 1 - L.COST)
        bb = np.array(bb); w = bb[bb > 0].sum(); lo = -bb[bb <= 0].sum()
        g["base"] = {"ALL": dict(pf=round(float(w / lo), 3), exp=round(float(bb.mean()), 5), win=round(float((bb > 0).mean()), 3))}
        g["logic"] += f" 비교 = 같은 종목 신호 앞뒤 2년 안 아무 날 사서 {H}거래일 보유."
    data = json.dumps(dict(groups=groups, cards=cards, series=series, nm=nm, tv=tv), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    T = open(TPL, encoding="utf-8").read()
    # 개별 종목이 많아 종목 칩 대신 로직 칩만 / EMA는 브라우저에서 계산해 용량 절약
    T = T.replace("const TKS=Object.keys(SER);", "const TKS=[];\nfor(const k in SER){const S=SER[k];if(!S.e20){S.e20=ema0(S.c,20);S.e60=ema0(S.c,60);}}")
    T = T.replace("const G=DATA.groups,", "const ema0=(a,n)=>{const k=2/(n+1);let e=null;return a.map(v=>e=e==null?v:v*k+e*(1-k));};\nconst G=DATA.groups,")
    leg = ('<span><b class="mk" style="background:#111">고점</b>고점(날짜)</span><span><b class="mk" style="background:#868e96">−50%</b>−50% 첫 터치</span>'
           '<span><b class="mk" style="background:#f08c00">n차</b>분할매수 체결</span><span><b class="mk" style="background:#d6271c">익절</b>부분·전량 익절</span>'
           '<span><b class="mk" style="background:#e8590c">트레일</b>남은 물량 트레일 청산</span><span><b class="mk" style="background:#1c6fd1">✕</b>−70% 손절</span><span>점선 = −50% / −55% 1차 / −65% 10차 / −70% 손절</span>')
    T = (T.replace("/*TITLE*/", title).replace("/*H1*/", h1).replace("/*SEARCH*/", "").replace("/*INTRO*/", intro).replace("/*LEGEND*/", leg)
         .replace("/*KEY*/", "gal_" + Path(path).stem[:40]))
    T = T.replace("/*LWC*/", open(LWC, encoding="utf-8").read()).replace("/*DATA*/", data)
    open(path, "w", encoding="utf-8").write(T)
    print(path, round(len(T.encode()) / 1e6, 2), "MB", len(cards), "cards")


if __name__ == "__main__":
    out = Path(sys.argv[1])
    intro = ("Jin 질문: “-55% 근처에서 1차 매수로 최대 -65%까지 총 10차 분할매수, 단기 반등 시 일부 청산, 계속 흘러내리는 종목 막는 안전장치.” "
             "카드 1장 = 실제 진입 1건(전부 표시). 보라 띠 = 고점→첫 매수, 색 띠 = 보유 구간. 위 칩으로 로직(E 추천 / B +20% 전량 / A 2년 보유)을 바꿔 봅니다.")
    build(["US"], out / "20261221_주도주반토막_10분할_부분청산_안전장치_미국.html", "주도주 반토막 10분할 매수 — 미국", "주도주 반토막 −55~−65% 10분할 · 미국 (1990~)", intro)
    build(["KR", "IPO"], out / "20261221_주도주반토막_10분할_부분청산_안전장치_국내.html", "주도주 반토막 10분할 매수 — 국내", "반토막 −55~−65% 10분할 · 국내 주도주(2010~)·신규상장(2015~)", intro)
