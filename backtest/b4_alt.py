"""기준봉 이후 (연속하락 매매 제외) 분할매수 대안 전략 비교 — 국장 전종목 2017~2026 (yfinance 수정주가).

S1 고점대비 하락 분할매수: 기준봉 이후 고점 대비 -a/-b/-c% 지정가 1:1:1
S2 이평선 터치 분할매수: 전일 EMA 값 지정가, 순서대로 1:1:1
공통 청산: 평단 +TP 지정가 익절 / 평단 -SL 종가 손절 / 첫 체결 후 20거래일 종가
S3 5일선 라이더: 기준봉 다음날 종가 매수, SMA5 종가 이탈 시 청산 (특징 분석용)
"""
from pathlib import Path
import numpy as np
import pandas as pd

BT = Path(__file__).parent
R = BT / "results_b4"
COST = 0.0023
WIN = 20       # 기준봉 후 첫 체결 허용 기간
HOLD = 20


def load():
    px = pd.concat([pd.read_parquet(R / f"px_{j}.parquet") for j in range(4)])
    meta = pd.read_csv(R / "meta.csv", dtype={"code": str})
    return px.sort_values(["code", "date"]), meta


def ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False, min_periods=n).mean().to_numpy()


def ladder(o, h, l, c, b, lim_fn, n_tr=3, tp=0.10, sl=0.10):
    """lim_fn(i, k, state) -> 그날 k번째 차수 지정가(또는 nan). 반환 ret, 이벤트."""
    n = len(c)
    qty = cost = 0.0
    k = 0
    first = None
    ev = []
    i = b + 1
    while i < n:
        if first is None and i - b > WIN:
            return None
        if qty > 0:
            avg = cost / qty
            # 익절 (체결 다음날부터) — 손절보다 먼저 보면 유리하므로 같은 날은 손절 우선
            if c[i] <= avg * (1 - sl) and l[i] <= avg * (1 - sl):
                stop_today = True
            else:
                stop_today = False
            if not stop_today and h[i] >= avg * (1 + tp) and ev[-1][0] < i:
                px = max(o[i], avg * (1 + tp))
                return dict(ret=px / avg - 1 - COST, n=k, ev=ev + [(i, "TP", px)], first=first)
        # 신규 체결
        while k < n_tr:
            lim = lim_fn(i, k)
            if lim is None or not np.isfinite(lim) or l[i] > lim:
                break
            px = min(o[i], lim)
            qty += 1.0 / px
            cost += 1.0
            k += 1
            first = i if first is None else first
            ev.append((i, f"B{k}", px))
        if qty > 0:
            avg = cost / qty
            if c[i] <= avg * (1 - sl):
                return dict(ret=c[i] / avg - 1 - COST, n=k, ev=ev + [(i, "SL", c[i])], first=first)
            if i - first >= HOLD:
                return dict(ret=c[i] / avg - 1 - COST, n=k, ev=ev + [(i, "TIME", c[i])], first=first)
        i += 1
    if qty > 0:
        avg = cost / qty
        return dict(ret=c[-1] / avg - 1 - COST, n=k, ev=ev + [(n - 1, "OPEN", c[-1])], first=first)
    return None


def run():
    px, meta = load()
    first = dict(zip(meta.code, pd.to_datetime(meta.first_date)))
    ix = pd.read_parquet(R / "idx.parquet")
    ks = ix[ix.tk == "^KS11"].set_index("date").Close.sort_index()
    ks_up = (ks > ks.ewm(span=20, adjust=False).mean())
    # 시장 전체 거래대금 순위
    px["amt"] = px.v * (px.h + px.l + px.c) / 3 / 1e8
    px["arank"] = px.groupby("date").amt.rank(ascending=False)
    LADS = {"고점-10/15/20": (.10, .15, .20), "고점-15/20/25": (.15, .20, .25), "고점-20/25/30": (.20, .25, .30)}
    MAS = {"EMA5/10/20": (5, 10, 20), "EMA10/20/60": (10, 20, 60), "EMA20/60/120": (20, 60, 120)}
    EXITS = [(tp, sl) for tp in (0.05, 0.10, 0.15) for sl in (0.07, 0.10, 0.15)]
    trades, feats = [], []
    for code, x in px.groupby("code", sort=False):
        n = len(x)
        if n < 200:
            continue
        o, h, l, c, v, amt, rk = (x[k].to_numpy(float) for k in ["o", "h", "l", "c", "v", "amt", "arank"])
        athp = x.athp.to_numpy(float)
        d = x.date.to_numpy()
        pc = np.r_[np.nan, c[:-1]]
        base = (h / pc >= 1.15) & (h / l >= 1.15) & (c / o >= 1.10) & (amt >= 500)
        E = {p: ema(c, p) for p in (5, 10, 20, 60, 120)}
        s5 = pd.Series(c).rolling(5).mean().to_numpy()
        hi250 = pd.Series(h).shift(1).rolling(250, min_periods=200).max().to_numpy()
        a20 = pd.Series(amt).shift(1).rolling(20, min_periods=10).mean().to_numpy()
        last_b = -99
        for b in np.where(base)[0]:
            if b < 130 or b + 2 >= n or b - last_b <= 5:
                last_b = b if b - last_b <= 5 else last_b
                continue
            if code in first and pd.Timestamp(d[b]) - first[code] < pd.Timedelta(days=180):
                continue  # 신규상장 6개월 이내 제외
            last_b = b
            ds = str(d[b])[:10]
            # ---- S3 라이더 특징 ----
            j = b + 1
            k = j
            while k < n and c[k] >= s5[k]:
                k += 1
            ride = k - j  # D+1부터 SMA5 종가 유지 일수
            f = dict(code=code, date=ds, yr=ds[:4], base_amt=amt[b], arank=rk[b], rel=amt[b] / a20[b] if a20[b] > 0 else np.nan,
                     chg=c[b] / pc[b] - 1, clv=(c[b] - l[b]) / (h[b] - l[b]), uw=(h[b] - c[b]) / (h[b] - l[b]),
                     gap1=o[j] / c[b] - 1, d1=c[j] / c[b] - 1, d1_hi=c[j] > h[b], d1_amt=amt[j] / amt[b],
                     nh52=bool(h[b] >= hi250[b]) if np.isfinite(hi250[b]) else None, ath=bool(h[b] >= athp[b]) if np.isfinite(athp[b]) else None,
                     run60=c[b - 1] / c[b - 61] - 1, gap20=c[b] / E[20][b] - 1, gap60=c[b] / E[60][b] - 1,
                     above60=bool(c[b - 1] > E[60][b - 1]), ks_up=bool(ks_up.asof(pd.Timestamp(d[b]))), ride=ride,
                     ret_d1=None)
            # S3 수익: D+1 종가 매수, SMA5 종가 이탈일 종가 청산(최대 60일)
            ex = min(k, j + 60, n - 1)
            f["s3_ret"] = c[ex] / c[j] - 1 - COST
            f["s3_days"] = ex - j
            feats.append(f)
            # ---- S1 / S2 ----
            for nm, lad in LADS.items():
                def lim(i, kk, lad=lad):
                    pk = h[b:i].max()
                    return pk * (1 - lad[kk])
                # 고점은 L1 체결 전까지만 갱신: 간단히 L1 이후 고정
                for tp, sl in EXITS:
                    st = {"pk": None}

                    def lim2(i, kk, lad=lad, st=st):
                        if st["pk"] is None or kk == 0:
                            st["pk"] = h[b:i].max()
                        return st["pk"] * (1 - lad[kk])
                    r = ladder(o, h, l, c, b, lim2, tp=tp, sl=sl)
                    if r:
                        trades.append(dict(code=code, date=ds, yr=ds[:4], fam="S1", strat=nm, tp=tp, sl=sl, ret=r["ret"], n=r["n"], last=r["ev"][-1][1]))
            for nm, ps in MAS.items():
                for tp, sl in EXITS:
                    def lim3(i, kk, ps=ps):
                        return E[ps[kk]][i - 1]
                    r = ladder(o, h, l, c, b, lim3, tp=tp, sl=sl)
                    if r:
                        trades.append(dict(code=code, date=ds, yr=ds[:4], fam="S2", strat=nm, tp=tp, sl=sl, ret=r["ret"], n=r["n"], last=r["ev"][-1][1]))
    T = pd.DataFrame(trades)
    F = pd.DataFrame(feats)
    T.to_csv(R / "alt_trades.csv.gz", index=False)
    F.to_csv(R / "alt_feats.csv", index=False)
    print(len(F), len(T))


if __name__ == "__main__":
    run()
