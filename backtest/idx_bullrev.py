"""지수·비트코인: 전일 장대양봉(+2% 이상) 다음날 그 양봉 저가 부근까지 밀리면 단기 하락 추세인가.

장대양봉(D0): 전일 종가 대비 +2% 이상, 양봉(종가>시가), 몸통이 고저폭의 50% 이상
D1 분류 (D0 고저폭 R 기준):
  저가 부근  : D1 저가 ≤ D0 저가 + 0.15R   ← 질문 대상
     ├ 저가 이탈 마감 : D1 종가 < D0 저가
     ├ 몸통 안 마감   : D0 저가 ≤ D1 종가 < D0 종가
     └ 회복 마감      : D1 종가 ≥ D0 종가
  절반 되돌림 : 0.15R < D1 저가 - D0 저가 ≤ 0.5R
  지지        : D1 저가가 D0 몸통 중간 위
D1 종가 기준 이후 1·3·5·10·20일 수익률, 5일 안에 D1 저가 이탈 확률
기간: 미국 지수 1990~, 코스피 1997~, 코스닥 2001~, 비트코인 2014~
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd

BT = Path(__file__).parent
NM = {"^IXIC": "나스닥", "^GSPC": "S&P500", "BTC-USD": "비트코인", "^KS11": "코스피", "^KQ11": "코스닥"}
START = {"^IXIC": "1990-01-01", "^GSPC": "1990-01-01", "BTC-USD": "2014-09-17", "^KS11": "1997-01-01", "^KQ11": "2001-01-01"}
H = (1, 3, 5, 10, 20)


def ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().to_numpy()


def build():
    D = pd.read_csv(BT / "results_idx/idx_daily.csv")
    rows, base = [], []
    charts = {}
    for tk, x in D.groupby("tk"):
        x = x[(x.date >= START[tk]) & (x.Open > 0) & ~((x.High == x.Low) & (x.Open == x.Close))].reset_index(drop=True)
        o, h, l, c = (x[k].to_numpy(float) for k in ["Open", "High", "Low", "Close"])
        d = x.date.to_numpy()
        n = len(c)
        e5, e20, e60 = ema(c, 5), ema(c, 20), ema(c, 60)
        for i in range(61, n - 1):
            # 비교용 기준선: 아무 날 종가 기준 이후 수익률
            if i + 20 < n:
                base.append(dict(tk=tk, **{f"r{k}": c[i + k] / c[i] - 1 for k in H}))
        for i in range(61, n - 1):
            chg = c[i] / c[i - 1] - 1
            rg = h[i] - l[i]
            if chg < 0.02 or c[i] <= o[i] or rg <= 0 or (c[i] - o[i]) / rg < 0.5:
                continue
            j = i + 1
            pos = (l[j] - l[i]) / rg
            if pos <= 0.15:
                g = "저가 부근"
                sub = "저가 이탈 마감" if c[j] < l[i] else ("몸통 안 마감" if c[j] < c[i] else "회복 마감")
            elif pos <= 0.5:
                g, sub = "절반 되돌림", ""
            else:
                g, sub = "지지", ""
            r = {f"r{k}": (c[j + k] / c[j] - 1) if j + k < n else np.nan for k in H}
            brk5 = bool(l[j + 1:j + 6].min() < l[j]) if j + 5 < n else None
            brk0 = bool(l[j + 1:j + 6].min() < l[i]) if j + 5 < n else None
            trend = "EMA20 위" if c[i - 1] > e20[i - 1] else "EMA20 아래"
            key = f"{tk}_{d[i]}"
            rows.append(dict(key=key, tk=tk, name=NM[tk], d0=d[i], chg0=chg, grp=g, sub=sub, d1chg=c[j] / c[i] - 1, pos=pos,
                             brk5=brk5, brk0=brk0, trend=trend, above60=bool(c[i - 1] > e60[i - 1]), **r))
            if g == "저가 부근":
                lo, hi = max(0, i - 160), min(n, j + 26)
                charts[key] = {"t": list(d[lo:hi]), "o": [float(f"{v:.6g}") for v in o[lo:hi]], "h": [float(f"{v:.6g}") for v in h[lo:hi]],
                               "l": [float(f"{v:.6g}") for v in l[lo:hi]], "c": [float(f"{v:.6g}") for v in c[lo:hi]],
                               "d0": d[i], "d1": d[j], "l0": float(f"{l[i]:.6g}"),
                               "mk": [[d[i], "D0", 0], [d[j], "D1", 0]] + [[d[j + k], f"P{k}", 0] for k in (5, 10, 20) if j + k < n]}
    return pd.DataFrame(rows), pd.DataFrame(base), charts


def st(y):
    y = y.dropna()
    return {"n": int(len(y)), "up": round(float((y > 0).mean()), 3) if len(y) else None,
            "avg": round(float(y.mean()), 4) if len(y) else None, "med": round(float(y.median()), 4) if len(y) else None}


if __name__ == "__main__":
    E, B, C = build()
    E.to_csv(BT / "results_idx/bullrev_events.csv", index=False)
    pd.set_option("display.width", 250)
    for tk in NM:
        e, b = E[E.tk == tk], B[B.tk == tk]
        print(f"\n===== {NM[tk]}  장대양봉 {len(e)}건")
        print(f"{'기준(아무 날)':>14}", " ".join(f"{k}일 {st(b[f'r{k}'])['up']*100:3.0f}% {st(b[f'r{k}'])['avg']*100:+.2f}%" for k in H))
        for g, y in list(e.groupby("grp")) + [(f"└{s}", y) for s, y in e[e.grp == "저가 부근"].groupby("sub")]:
            print(f"{g:>14} n{len(y):>4}", " ".join(f"{k}일 {st(y[f'r{k}'])['up']*100:3.0f}% {st(y[f'r{k}'])['avg']*100:+.2f}%" for k in H),
                  f"| 5일내 D1저가이탈 {y.brk5.mean()*100:3.0f}% D0저가이탈 {y.brk0.mean()*100:3.0f}%")
    json.dump(C, open(BT / "results_idx/bullrev_charts.json", "w"), ensure_ascii=False, separators=(",", ":"))
