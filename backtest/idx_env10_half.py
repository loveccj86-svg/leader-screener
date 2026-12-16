"""엔벨로프 10·10 하단 터치 신호 → 절반 익절 + 나머지 본전 손절 전략 격자 검증

진입: 하단선(SMA10×0.9) 지정가, 신호 정의는 idx_env10.py와 같음
1차 익절 TP1: 절반 매도. 그 다음 날부터 나머지 손절선 = 진입가(본전)
나머지 청산: 2차 익절 TP2 / 본전 손절 / 보유 한도 T일 종가
초기 손절 S (1차 익절 전, 전량): 없음 또는 −x%
T일까지 1차 익절 못 하면 T일 종가 전량 정리
같은 캔들에서 손절과 익절이 겹치면 손절 우선. 시가 갭은 시가 체결. 0일은 터치 이후만 보므로
0일 저가로 손절 판정, 0일 익절은 종가가 목표 이상일 때만 종가 체결. 비용 왕복 0.23%.
"""
import itertools, json
from pathlib import Path
import numpy as np
import pandas as pd

BT = Path(__file__).parent
COST = 0.0023
d = json.load(open(BT / "results_idx/env10.json"))
S = {tk: {k: np.array(v) if k != "d" else v for k, v in s.items()} for tk, s in d["series"].items()}
EV = d["ev"]


def sim(r, tp1, sl, tp2, T, half=0.5):
    s = S[r["tk"]]; o, h, l, c = s["o"], s["h"], s["l"], s["c"]; i = r["i"]; e = r["ent"]; n = len(c)
    T = min(T, n - 1 - i)
    if T < 1:
        return None
    t1, stp, t2 = e * (1 + tp1), (e * (1 + sl) if sl else None), (e * (1 + tp2) if tp2 else None)
    pos, got, done1, be_from, days = 1.0, 0.0, False, None, T
    for k in range(0, T + 1):
        j = i + k
        if not done1:
            if stp is not None and (l[j] <= stp):   # 손절 우선
                px = min(o[j], stp) if k > 0 else stp
                return dict(ret=got + pos * (px / e - 1) - COST, d=k, tp1=False, how="손절")
            hit = (c[j] >= t1) if k == 0 else (h[j] >= t1)
            if hit:
                px = c[j] if k == 0 else max(o[j], t1)
                got += half * (px / e - 1); pos -= half; done1 = True; be_from = k + 1
                if t2 and k > 0 and h[j] >= t2:
                    return dict(ret=got + pos * (t2 / e - 1) - COST, d=k, tp1=True, how="2차 익절")
                continue
        else:
            if k >= be_from and l[j] <= e:
                px = min(o[j], e)
                return dict(ret=got + pos * (px / e - 1) - COST, d=k, tp1=True, how="본전")
            if t2 and h[j] >= t2:
                px = max(o[j], t2)
                return dict(ret=got + pos * (px / e - 1) - COST, d=k, tp1=True, how="2차 익절")
    return dict(ret=got + pos * (c[i + T] / e - 1) - COST, d=T, tp1=done1, how="기간 만료")


def agg(rs):
    rs = [x for x in rs if x]
    a = np.array([x["ret"] for x in rs]); p, q = a[a > 0].sum(), -a[a < 0].sum()
    return dict(n=len(a), mean=a.mean(), med=float(np.median(a)), win=(a > 0).mean(), pf=p / q if q > 0 else 99,
                worst=a.min(), hold=np.mean([x["d"] for x in rs]), tp1=np.mean([x["tp1"] for x in rs]))


TP1 = [0.02, 0.03, 0.04, 0.05, 0.06, 0.08]
SL = [None, -0.05, -0.07, -0.10, -0.15]
TP2 = [None, 0.08, 0.10, 0.12, 0.15, 0.20]
TT = [5, 10, 20, 40, 60]
rows = []
for tp1, sl, tp2, T in itertools.product(TP1, SL, TP2, TT):
    if tp2 and tp2 <= tp1:
        continue
    res = {}
    for nm, f in [("IXIC", lambda r: r["tk"] == "^IXIC"), ("NDX", lambda r: r["tk"] == "^NDX"),
                  ("앞", lambda r: r["tk"] == "^NDX" and r["date"] < "2005"), ("뒤", lambda r: r["tk"] == "^NDX" and r["date"] >= "2005"),
                  ("IX앞", lambda r: r["tk"] == "^IXIC" and r["date"] < "2005"), ("IX뒤", lambda r: r["tk"] == "^IXIC" and r["date"] >= "2005")]:
        res[nm] = agg([sim(r, tp1, sl, tp2, T) for r in EV if f(r)])
    row = dict(tp1=tp1, sl=sl or 0, tp2=tp2 or 0, T=T)
    for nm, a in res.items():
        for k, v in a.items():
            row[f"{nm}_{k}"] = v
    row["robust"] = min(res[k]["mean"] for k in res)
    rows.append(row)
R = pd.DataFrame(rows)
R.to_csv(BT / "results_idx/env10_half_grid.csv", index=False)
# 기준 전략
base = []
for T in TT:
    for nm, tk in [("IXIC", "^IXIC"), ("NDX", "^NDX")]:
        a = agg([sim(r, 9.0, None, None, T) for r in EV if r["tk"] == tk])
        base.append(dict(전략=f"{T}일 보유 후 전량", 지수=nm, **a))
    for tp in (0.03, 0.05):
        for nm, tk in [("IXIC", "^IXIC"), ("NDX", "^NDX")]:
            a = agg([sim(r, tp, None, None, T, half=1.0) for r in EV if r["tk"] == tk])
            base.append(dict(전략=f"+{tp:.0%} 전량 익절, 최대 {T}일", 지수=nm, **a))
pd.DataFrame(base).to_csv(BT / "results_idx/env10_half_base.csv", index=False)
pd.set_option("display.width", 250)
cols = ["tp1", "sl", "tp2", "T", "IXIC_mean", "IXIC_win", "IXIC_worst", "NDX_mean", "NDX_win", "NDX_worst", "NDX_pf", "앞_mean", "뒤_mean", "IX앞_mean", "IX뒤_mean", "NDX_hold", "robust"]
print(R.sort_values("robust", ascending=False)[cols].head(25).round(4).to_string())
print(pd.DataFrame(base).round(4).to_string())


# 민감도 & 종가 진입 점검
def sim_close(r, *a, **k):
    r2 = dict(r); s = S[r["tk"]]; r2["ent"] = float(s["c"][r["i"]]); r2["i"] = r["i"]
    # 종가 진입: 0일 판정 없이 다음 날부터 (0일 종가 = 진입가이므로 0일 손절·익절 없음)
    x = sim(dict(r2, i=r["i"] + 1, ent=r2["ent"]), *a, **k)
    return x
if __name__ == "__main__":
    print("\n민감도: 1차 익절 x 나머지 청산 (T=20, 초기 손절 없음), 평균 IXIC/NDX")
    for tp2 in (None, 0.08, 0.10, 0.15):
        print("TP2", tp2, " ".join(f"{t:.0%}:{R[(R.tp1==t)&(R.sl==0)&(R.tp2==(tp2 or 0))&(R['T']==20)].IXIC_mean.values[0]:.3f}/{R[(R.tp1==t)&(R.sl==0)&(R.tp2==(tp2 or 0))&(R['T']==20)].NDX_mean.values[0]:.3f}" for t in TP1 if not tp2 or tp2 > t))
    print("\n종가 진입으로 바꾸면")
    for nm, args in [("절반+5%·나머지 +8%/본전·10일", (0.05, None, 0.08, 10)), ("절반+5%·나머지 본전·20일", (0.05, None, None, 20)),
                     ("+5% 전량·10일", (0.05, None, None, 10, 1.0)), ("10일 보유", (9, None, None, 10)), ("절반+5%·나머지 +8%/본전·10일 (하단선)", None)]:
        for tk in ("^IXIC", "^NDX"):
            a = agg([sim_close(r, *args) for r in EV if r["tk"] == tk]) if args else agg([sim(r, 0.05, None, 0.08, 10) for r in EV if r["tk"] == tk])
            print(nm, tk, {k: round(v, 4) for k, v in a.items()})
    print("\n추천안 결과 상세 (하단선 진입, 절반 +5% / 나머지 +8% 또는 본전 / 최대 10일)")
    out = []
    for r in EV:
        x = sim(r, 0.05, None, 0.08, 10); out.append(dict(tk=r["tk"], date=r["date"], era=r["era"], **x))
    O = pd.DataFrame(out); print(O.groupby(["tk", "how"]).ret.agg(["count", "mean"]).round(4)); print(O.sort_values("ret").head(6).to_string())
    O.to_csv(BT / "results_idx/env10_half_trades.csv", index=False)
