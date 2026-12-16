"""나스닥 엔벨로프(SMA10 -10%) 하단 터치 후 반등 검증 (1990~)

정의 (screener/charts.py 엔벨로프: SMA10 -10%)
  하단선 L[t] = 종가 SMA10[t] × 0.90  (당일 종가 포함 10일 — 장중에는 전일까지 9일+당일 값으로 근사)
  터치일     : 장중 저가 ≤ L[t]
  신호(묶음) : 터치일 중, 직전 신호 이후 종가가 SMA10 위로 한 번이라도 올라선 뒤의 첫 터치 (연속 터치는 1건)
  진입가     : L[t] (시가가 이미 L 아래면 시가)
  N일 창     : 신호일(0일) ~ N거래일 후, N = 1,2,5,10,20,60
     최대 반등 = max(0일 종가, 1~N일 고가) / 진입가 − 1,  걸린 일수 = 그 날까지 거래일
     종료 수익 = N일 후 종가 / 진입가 − 1 − 0.23%(왕복 비용)
     최대 낙폭 = min(0~N일 저가) / 진입가 − 1
  비교 기준  : 아무 날 종가 매수 같은 지표
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd

BT = Path(__file__).parent
NM = {"^IXIC": "나스닥 종합", "^NDX": "나스닥100"}
H = (1, 2, 5, 10, 20, 60)
COST = 0.0023
ERAS = [("닷컴 붕괴", "2000-03-01", "2002-10-31"), ("2008 금융위기", "2007-10-01", "2009-03-31"),
        ("2020 코로나", "2020-02-01", "2020-04-30"), ("2022 긴축", "2022-01-01", "2022-12-31"), ("2025 관세 쇼크", "2025-03-01", "2025-05-31"),
        ("2026", "2026-01-01", "2026-12-31")]


def era(d):
    for n, a, b in ERAS:
        if a <= d <= b:
            return n
    return "1990년대" if d < "2000-01-01" else "그 외 평상시"


def run():
    D = pd.read_csv(BT / "results_idx/idx_daily.csv")
    ev, base, series, raw = [], [], {}, {}
    for tk in NM:
        x = D[(D.tk == tk) & (D.date >= "1989-01-01")].reset_index(drop=True)
        o, h, l, c = (x[k].to_numpy(float) for k in ["Open", "High", "Low", "Close"])
        d = x.date.to_numpy(); n = len(c)
        sma = pd.Series(c).rolling(10).mean().to_numpy(); L = sma * 0.9
        s0 = int(np.argmax(d >= "1990-01-01"))
        series[tk] = dict(d=list(d[s0 - 70:]), v=[int(v // 1e6) for v in x.Volume.to_numpy(float)[s0 - 70:]], o=[round(v, 2) for v in o[s0 - 70:]], h=[round(v, 2) for v in h[s0 - 70:]],
                          l=[round(v, 2) for v in l[s0 - 70:]], c=[round(v, 2) for v in c[s0 - 70:]])
        armed, ntouch = True, 0
        for i in range(s0, n):
            for k in H:
                if i + k < n:
                    w = slice(i + 1, i + k + 1)
                    base.append(dict(tk=tk, k=k, end=c[i + k] / c[i] - 1 - COST, mx=max(h[w].max(), c[i]) / c[i] - 1,
                                     dd=min(l[w].min(), c[i]) / c[i] - 1))
            if c[i] > sma[i]:
                armed = True
            if l[i] > L[i]:
                continue
            ntouch += 1
            if not armed:
                continue
            armed = c[i] > sma[i]
            ent = min(L[i], o[i])
            r = dict(tk=tk, date=d[i], i=i - (s0 - 70), era=era(d[i]), ent=round(ent, 2), lo=round(l[i], 2),
                     c0=round(c[i] / ent - 1, 4), gap=bool(o[i] < L[i]), dist=round(c[i] / sma[i] - 1, 4))
            for k in H:
                if i + k >= n:
                    r[f"mx{k}"] = r[f"end{k}"] = r[f"dd{k}"] = r[f"t{k}"] = None
                    continue
                hh = np.concatenate([[c[i]], h[i + 1:i + k + 1]])
                j = int(np.argmax(hh))
                r[f"mx{k}"] = round(hh[j] / ent - 1, 4); r[f"t{k}"] = j
                r[f"end{k}"] = round(c[i + k] / ent - 1 - COST, 4)
                r[f"dd{k}"] = round(l[i:i + k + 1].min() / ent - 1, 4)
            hh60 = np.concatenate([[c[i]], h[i + 1:i + 61]])
            for th in (3, 5, 10):
                hit = np.nonzero(hh60 >= ent * (1 + th / 100))[0]
                r[f"f{th}"] = int(hit[0]) if len(hit) else None
            # 바닥: 신호 이후 종가가 SMA10 위로 회복하기 전까지의 최저가
            j = i
            while j + 1 < n and c[j] <= sma[j]:
                j += 1
            seg = l[i:j + 1]; b = i + int(np.argmin(seg))
            r["bot"] = round(l[b] / ent - 1, 4); r["bdate"] = d[b]; r["bi"] = b - (s0 - 70)
            r["rec"] = d[j] if c[j] > sma[j] else None; r["recd"] = (j - i) if c[j] > sma[j] else None
            ev.append(r)
        raw[tk] = ntouch
    E = pd.DataFrame(ev); B = pd.DataFrame(base)
    return E, B, series, raw


def stats(g, k):
    g = g.dropna(subset=[f"end{k}"])
    if not len(g):
        return None
    e = g[f"end{k}"]; pos, neg = e[e > 0].sum(), -e[e < 0].sum()
    return dict(n=len(g), mx_mean=g[f"mx{k}"].mean(), mx_med=g[f"mx{k}"].median(), t_med=g[f"t{k}"].median(),
                end_mean=e.mean(), end_med=e.median(), win=(e > 0).mean(), pf=(pos / neg if neg > 0 else None),
                p3=(g[f"mx{k}"] >= .03).mean(), p5=(g[f"mx{k}"] >= .05).mean(), p10=(g[f"mx{k}"] >= .10).mean(),
                dd_mean=g[f"dd{k}"].mean(), dd_min=g[f"dd{k}"].min(), dd_med=g[f"dd{k}"].median())


if __name__ == "__main__":
    E, B, S, raw = run()
    out = BT / "results_idx"
    E.to_csv(out / "env10_events.csv", index=False)
    res = dict(raw=raw, summary={}, base={}, era={})
    for tk in NM:
        g = E[E.tk == tk]
        res["summary"][tk] = {k: stats(g, k) for k in H}
        bb = B[(B.tk == tk)]
        res["base"][tk] = {k: dict(mx_mean=bb[bb.k == k].mx.mean(), end_mean=bb[bb.k == k].end.mean(),
                                   win=(bb[bb.k == k].end > 0).mean(), p3=(bb[bb.k == k].mx >= .03).mean(),
                                   p5=(bb[bb.k == k].mx >= .05).mean(), dd_mean=bb[bb.k == k].dd.mean()) for k in H}
        res["era"][tk] = {e: {k: stats(gg, k) for k in (5, 20, 60)} for e, gg in g.groupby("era")}
    json.dump(dict(res=res, ev=E.replace({np.nan: None}).to_dict("records"), series=S),
              open(out / "env10.json", "w"), ensure_ascii=False, default=float)
    print(raw, E.groupby("tk").size().to_dict())
    for tk in NM:
        g = E[E.tk == tk]
        print(tk, "첫 도달일 중앙(60일 안):", {t: (g[f"f{t}"].median(), g[f"f{t}"].notna().mean()) for t in (3, 5, 10)})
    for tk in NM:
        print(tk)
        for k in H:
            s = res["summary"][tk][k]; b = res["base"][tk][k]
            print(f" {k:>2}일 n={s['n']} 최대반등 평균 {s['mx_mean']:.2%} 중앙 {s['mx_med']:.2%} 걸린일 {s['t_med']:.0f} | 종료 {s['end_mean']:.2%} 승 {s['win']:.0%} PF {s['pf'] or 0:.2f} | +3% {s['p3']:.0%} +5% {s['p5']:.0%} +10% {s['p10']:.0%} | 낙폭 {s['dd_mean']:.2%} 최악 {s['dd_min']:.2%} || 기준 반등 {b['mx_mean']:.2%} 종료 {b['end_mean']:.2%} 승 {b['win']:.0%} +3% {b['p3']:.0%}")
    print(E[E.tk == "^IXIC"][["date", "era", "mx20", "end20", "dd20", "bot", "recd"]].to_string())
