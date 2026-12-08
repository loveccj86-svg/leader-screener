"""기준봉 이후 '큰 시세' 노리는 대안 진입 비교 (결과값만).

A 돌파: D+1~D+10 안에 기준봉 고가를 넘으면 그 가격(갭이면 시가) 매수 / 손절 = 돌파일 이후 기준봉 몸통 중간 장중 이탈
B 눌림 후 5일선 회복: 종가가 SMA5 아래로 한 번 내려갔다가 다시 SMA5 위로 마감한 첫날 종가 매수 / 손절 = 눌림 구간 최저가 장중 이탈
C EMA3/5/10 분할매수 + 전일 EMA10 장중 손절 + 평단 +5% 절반 익절 → 나머지 추세 홀딩
홀딩(A·B 전체, C 나머지 절반): c10 / c20 / tr25 (최고 종가 -25%) / c5
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from b4_alt import ema, COST  # noqa: E402
from b4_ma5 import summ  # noqa: E402

R = Path(__file__).parent / "results_b4"
MAXH = 120


def hold_exit(c, i, peak, s5, e10, e20, hd):
    return (hd == "c5" and c[i] < s5[i]) or (hd == "c10" and c[i] < e10[i]) or (hd == "c20" and c[i] < e20[i]) or \
        (hd == "tr25" and c[i] <= peak * 0.75)


def run_single(o, h, l, c, s5, e10, e20, j, ent, stop_lv, hd, switch=0.10):
    """j일에 ent 매수. 수익 +switch 전에는 stop_lv 장중 손절, 이후 홀딩 규칙."""
    n = len(c)
    peak = ent
    p2 = False
    for i in range(j + 1, min(n, j + 1 + MAXH)):
        if not p2 and l[i] < stop_lv:
            return min(o[i], stop_lv) / ent - 1 - COST, i - j, peak / ent - 1
        peak = max(peak, c[i])
        if not p2 and c[i] >= ent * (1 + switch):
            p2 = True
        if p2 and hold_exit(c, i, peak, s5, e10, e20, hd):
            return c[i] / ent - 1 - COST, i - j, peak / ent - 1
    i = min(n - 1, j + MAXH)
    return c[i] / ent - 1 - COST, i - j, peak / ent - 1


def run_C(o, h, l, c, e, s5, e10, e20, b, hd):
    n = len(c)
    qty = cost = 0.0
    k = 0
    first = None
    lf = -1
    half = False
    real = 0.0
    peak = None
    for i in range(b + 1, n):
        if first is None and i - b > 20:
            return None
        if qty > 0:
            avg = cost / (qty + (qty if half else 0))  # 평단 고정용
        if qty > 0 and not half and lf < i:
            avg = cost / qty
            if not o[i] < e[10][i - 1] and h[i] >= avg * 1.05:
                real += qty / 2 * max(o[i], avg * 1.05)
                qty /= 2
                half = True
                peak = c[i]
                pavg = avg
                continue
        if not half:
            for lvl in (3, 5, 10)[k:]:
                lim = e[lvl][i - 1]
                if l[i] > lim:
                    break
                px = min(o[i], lim)
                qty += 1 / px
                cost += 1
                k += 1
                first = i if first is None else first
                lf = i
            if qty > 0 and l[i] < e[10][i - 1]:
                px = min(o[i], e[10][i - 1])
                return (real + qty * px) / cost - 1 - COST, i - first, None
        else:
            peak = max(peak, c[i])
            if l[i] < pavg:  # 절반 익절 뒤 나머지는 본전 아래로 안 내려가게
                return (real + qty * min(o[i], pavg)) / cost - 1 - COST, i - first, peak / pavg - 1
            if hold_exit(c, i, peak, s5, e10, e20, hd) or i - first >= MAXH:
                return (real + qty * c[i]) / cost - 1 - COST, i - first, peak / pavg - 1
    if qty > 0:
        return (real + qty * c[-1]) / cost - 1, n - 1 - first, None
    return None


def main():
    px = pd.concat([pd.read_parquet(R / f"pxL_{j}.parquet") for j in range(10)]).sort_values(["code", "date"])
    meta = pd.read_csv(R / "meta.csv", dtype={"code": str})
    first = dict(zip(meta.code, pd.to_datetime(meta.first_date)))
    px["amt"] = px.v * (px.h + px.l + px.c) / 3 / 1e8
    HD = ("c5", "c10", "c20", "tr25")
    rows = []
    for code, x in px.groupby("code", sort=False):
        if len(x) < 200:
            continue
        o, h, l, c, amt = (x[k].to_numpy(float) for k in ["o", "h", "l", "c", "amt"])
        athp = x.athp.to_numpy(float)
        d = x.date.dt.strftime("%Y-%m-%d").to_numpy()
        n = len(c)
        pc = np.r_[np.nan, c[:-1]]
        base = (h / pc >= 1.15) & (h / l >= 1.15) & (c / o >= 1.10) & (amt >= 500)
        s5 = pd.Series(c).rolling(5).mean().to_numpy()
        e = {p: ema(c, p) for p in (3, 5, 10, 20)}
        e10, e20 = e[10], e[20]
        last_b = -99
        for b in np.where(base)[0]:
            if b < 130 or b - last_b <= 5:
                last_b = b if b - last_b <= 5 else last_b
                continue
            if code in first and pd.Timestamp(d[b]) - first[code] < pd.Timedelta(days=180):
                continue
            last_b = b
            meta_ = (code, d[b], d[b][:4], bool(h[b] >= athp[b]), amt[b])
            # A 돌파
            for j in range(b + 1, min(n - 1, b + 11)):
                if h[j] > h[b]:
                    ent = max(o[j], h[b])
                    mid = (o[b] + c[b]) / 2
                    for hd in HD:
                        r = run_single(o, h, l, c, s5, e10, e20, j, ent, mid, hd)
                        rows.append((*meta_, "A 기준봉 고가 돌파", hd, *r))
                    break
            # B 눌림 후 5일선 회복
            dipped = False
            dl = np.inf
            for j in range(b + 1, min(n - 1, b + 21)):
                if c[j] < s5[j]:
                    dipped = True
                if dipped:
                    dl = min(dl, l[j])
                if dipped and c[j] >= s5[j]:
                    for hd in HD:
                        r = run_single(o, h, l, c, s5, e10, e20, j, c[j], dl, hd)
                        rows.append((*meta_, "B 눌림 후 5일선 회복", hd, *r))
                    break
            # C EMA 분할 + 절반 익절 + 추세 홀딩
            for hd in HD:
                r = run_C(o, h, l, c, e, s5, e10, e20, b, hd)
                if r:
                    rows.append((*meta_, "C EMA3/5/10 + 절반익절 + 홀딩", hd, r[0], r[1], r[2] if r[2] is not None else np.nan))
    T = pd.DataFrame(rows, columns=["code", "date", "yr", "ath", "amt", "strat", "hold", "ret", "days", "mfe"])
    T.to_csv(R / "bigwin.csv.gz", index=False)
    pd.set_option("display.width", 250)
    S = summ(T, ["strat", "hold"])
    print(S.round(3).to_string())
    print(summ(T[T.ath], ["strat", "hold"]).round(3).to_string())


if __name__ == "__main__":
    main()
