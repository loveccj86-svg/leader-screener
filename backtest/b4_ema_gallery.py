"""EMA3/5/10 분할매수 + 전일 EMA10 장중 이탈 손절 + 평단 +5%(역사적 신고가 +10%) 익절 — 차트 모아보기용 데이터."""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from b4_alt import load, ema, COST  # noqa: E402

R = Path(__file__).parent / "results_b4"
FROM = "2026-06-01"
PRE, POST = 130, 20


def run_ev(o, h, l, c, e, b, tp):
    n = len(c)
    qty = cost = 0.0
    k = 0
    first = None
    last_fill = -1
    ev = [(b, "BASE", h[b])]
    for i in range(b + 1, n):
        if first is None and i - b > 20:
            return None
        if qty > 0 and last_fill < i:
            avg = cost / qty
            lv = e[10][i - 1]
            if not o[i] < lv and h[i] >= avg * (1 + tp):
                px = max(o[i], avg * (1 + tp))
                return ev + [(i, "TP", px)], px / avg - 1 - COST, avg, k, "익절"
        for lvl in (3, 5, 10)[k:]:
            lim = e[lvl][i - 1]
            if l[i] > lim:
                break
            px = min(o[i], lim)
            qty += 1 / px
            cost += 1
            k += 1
            first = i if first is None else first
            last_fill = i
            ev.append((i, f"B{k}", px))
        if qty > 0:
            avg = cost / qty
            lv = e[10][i - 1]
            if l[i] < lv:
                px = min(o[i], lv)
                return ev + [(i, "SL", px)], px / avg - 1 - COST, avg, k, "손절"
            if i - first >= 20:
                return ev + [(i, "TIME", c[i])], c[i] / avg - 1 - COST, avg, k, "만기"
    if qty > 0:
        avg = cost / qty
        return ev, c[-1] / avg - 1, avg, k, "진행중"
    return ev, None, None, 0, "매수 대기"


def main():
    px, meta = load()
    names = dict(zip(meta.code, meta.name))
    mkt = dict(zip(meta.code, meta.market))
    first = dict(zip(meta.code, pd.to_datetime(meta.first_date)))
    px["amt"] = px.v * (px.h + px.l + px.c) / 3 / 1e8
    secs = {"ath": [], "nh": [], "no": []}
    charts = {}
    for code, x in px.groupby("code", sort=False):
        if len(x) < 200 or x.date.iloc[-1] < pd.Timestamp(FROM):
            continue
        o, h, l, c, v, amt = (x[k].to_numpy(float) for k in ["o", "h", "l", "c", "v", "amt"])
        athp = x.athp.to_numpy(float)
        d = x.date.dt.strftime("%Y-%m-%d").to_numpy()
        pc = np.r_[np.nan, c[:-1]]
        base = (h / pc >= 1.15) & (h / l >= 1.15) & (c / o >= 1.10) & (amt >= 500)
        e = {p: ema(c, p) for p in (3, 5, 10, 20)}
        hi250 = pd.Series(h).shift(1).rolling(250, min_periods=200).max().to_numpy()
        last_b = -99
        for b in np.where(base)[0]:
            if b < 130 or b - last_b <= 5:
                last_b = b if b - last_b <= 5 else last_b
                continue
            if code in first and pd.Timestamp(d[b]) - first[code] < pd.Timedelta(days=180):
                continue
            last_b = b
            if d[b] < FROM:
                continue
            typ = "ath" if h[b] >= athp[b] else ("nh" if h[b] >= hi250[b] else "no")
            tp = 0.10 if typ == "ath" else 0.05
            r = run_ev(o, h, l, c, e, b, tp)
            if r is None:
                continue
            ev, ret, avg, nb, st = r
            end = min(len(c), ev[-1][0] + POST + 1) if st not in ("진행중", "매수 대기") else len(c)
            lo = max(0, b - PRE)
            key = f"{code}_{d[b]}"
            sl = e[10][len(c) - 1] if st == "진행중" else None
            charts[key] = {"t": list(d[lo:end]), "o": [round(float(z)) for z in o[lo:end]], "h": [round(float(z)) for z in h[lo:end]],
                           "l": [round(float(z)) for z in l[lo:end]], "c": [round(float(z)) for z in c[lo:end]],
                           "v": [int(z) for z in v[lo:end]],
                           "mk": [[d[i], kd, round(float(p))] for i, kd, p in ev], "avg": round(float(avg)) if avg else None}
            secs[typ].append({"sym": key, "code": code, "name": names.get(code, code), "ix": mkt.get(code, ""),
                              "base": d[b], "amt": round(float(amt[b])), "chg": round(float(c[b] / pc[b] - 1), 4),
                              "st": st, "ret": None if ret is None else round(float(ret), 4), "nb": nb, "tp": tp,
                              "hold": (ev[-1][0] - next((i for i, k_, _ in ev if k_ == "B1"), ev[-1][0])) if nb else None,
                              "stop": round(float(sl)) if sl else None})
    for k in secs:
        secs[k].sort(key=lambda r: r["base"], reverse=True)
    # 장기 통계 (2017~2026, 같은 규칙)
    T = pd.read_csv(R / "ema_ladder.csv.gz")
    T = T[(T["mode"] == "intraday") & (T.buf == 0)]
    stat = {}
    for typ, nm, tp in [("ath", "역사적 신고가", 0.10), ("nh", "52주 신고가", 0.05), ("no", "신고가 아님", 0.05)]:
        y = T[(T.typ == nm) & (T.tp == tp)].ret
        stat[typ] = {"n": int(len(y)), "win": round(float((y > 0).mean()), 3), "avg": round(float(y.mean()), 4),
                     "pf": round(float(y[y > 0].sum() / -y[y <= 0].sum()), 2)}
    out = {"asof": str(px.date.max().date()), "from": FROM, "sections": secs, "charts": charts, "stat": stat}
    Path("/home/claude/emapage").mkdir(exist_ok=True)
    s = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    Path("/home/claude/emapage/charts_KR.json").write_text(s)
    print({k: len(v) for k, v in secs.items()}, len(s) / 1e6, stat)


if __name__ == "__main__":
    main()
