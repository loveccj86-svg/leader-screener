"""봇4 연속하락 분할매수 백테스트 — 에피소드 추출 + 규칙 그리드.

데이터
  A: results_bot4/ohlcv.csv.gz  국장 전종목 2026-06-01~11-30 (FDR)  → 봇4 실제 목록 + 같은 기간 재현
  B: results_leaders/{leaders_px,pl_px}.csv.gz  과거·현재 주도주 793종목 2004~2026 (yfinance 수정주가)
     → 역사적/52주 신고가·기준선120 판정이 가능한 장기 표본 (종목 선정 편향 있음)
"""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from b4_engine import simulate, stats  # noqa: E402

BT = Path(__file__).parent
OUT = BT / "results_b4"
OUT.mkdir(exist_ok=True)
WIN = 29          # 기준봉 후 D+29 까지 (봇4 실제 최대값)
MIN_HIST = 120    # 기준봉 이전 최소 봉수 (신규상장 제외 + 기준선120)
SLS = [None, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.10, 0.12, 0.15]
ENTRIES = {"345": (3, 4, 5), "34": (3, 4), "3": (3,), "45": (4, 5), "4": (4,)}


def load_A():
    px = pd.read_csv(BT / "results_bot4/ohlcv.csv.gz", dtype={"code": str}, parse_dates=["date"])
    px = px.rename(columns={"open": "o", "high": "h", "low": "l", "close": "c", "volume": "v"})
    px = px[px.v > 0]
    names = json.loads((BT / "results_bot4/meta.json").read_text())["names"]
    return px.sort_values(["code", "date"]), names


def load_B():
    a = pd.read_csv(BT / "results_leaders/leaders_px.csv.gz")
    b = pd.read_csv(BT / "results_leaders/pl_px.csv.gz")
    px = pd.concat([b, a]).rename(columns={"Date": "date", "Open": "o", "High": "h", "Low": "l", "Close": "c",
                                            "Volume": "v"})
    px = px[px.ticker.astype(str).str.endswith((".KS", ".KQ"))]
    px["code"] = px.ticker.str[:6]
    px["date"] = pd.to_datetime(px.date)
    px = px.drop_duplicates(["code", "date"], keep="last")
    px = px[(px.v > 0) & (px.c > 0)]
    names = {}
    for f in ["results_leaders/pl_meta.csv", "results_leaders/leaders_set.csv"]:
        try:
            m = pd.read_csv(BT / f, dtype=str)
            kc = next(c for c in m.columns if c.lower() in ("tk", "ticker", "code"))
            nc = next(c for c in m.columns if c.lower() in ("name", "nm", "종목명"))
            names.update(dict(zip(m[kc].str[:6], m[nc])))
        except Exception as e:  # noqa: BLE001
            print("names", f, e)
    return px.sort_values(["code", "date"]), names


def ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False, min_periods=n).mean().to_numpy()


def episodes(px, src, min_amt_eok, date_from=None, ath_ok=True):
    rows = []
    for code, x in px.groupby("code", sort=False):
        x = x.reset_index(drop=True)
        n = len(x)
        if n < 40:
            continue
        o, h, l, c, v = (x[k].to_numpy(float) for k in "ohlcv")
        d = x.date.to_numpy()
        amt = v * (h + l + c) / 3 / 1e8  # 억
        pc = np.r_[np.nan, c[:-1]]
        base = (h / pc >= 1.15) & (h / l >= 1.15) & (c / o >= 1.10) & (amt >= min_amt_eok)
        e20 = ema(c, 20)
        hh = pd.Series(h).rolling(120, min_periods=120).max().to_numpy()
        ll = pd.Series(l).rolling(120, min_periods=120).min().to_numpy()
        kj = (hh + ll) / 2
        hi250 = pd.Series(h).shift(1).rolling(250, min_periods=250).max().to_numpy()
        athp = pd.Series(h).shift(1).cummax().to_numpy()
        amt20 = pd.Series(amt).shift(1).rolling(20, min_periods=10).mean().to_numpy()
        bidx = np.where(base)[0]
        seen = {}
        for b in bidx:
            if b < (MIN_HIST if src == "B" else 20):
                continue
            s0 = b + 1
            while s0 < min(n, b + WIN + 1):
                # 다음 하락 시작
                i = s0
                while i < n and not c[i] < c[i - 1]:
                    i += 1
                if i >= n or i + 2 - b > WIN or i + 2 >= n:
                    break
                j = i
                while j < n and c[j] < c[j - 1]:
                    j += 1
                L = j - i
                if L >= 3:
                    seen[i] = (b, L)  # 늦은 기준봉이 덮어씀
                s0 = j + 1
        for s, (b, L) in seen.items():
            e3 = s + 2
            if date_from is not None and d[e3] < np.datetime64(date_from):
                continue
            peak = h[b:s].max()
            nh52 = bool(peak >= hi250[b]) if not np.isnan(hi250[b]) else None
            nath = bool(peak >= athp[b]) if (ath_ok and not np.isnan(athp[b])) else None
            def kjd(i):
                if i >= n or np.isnan(kj[i]):
                    return np.nan, None
                ov = (l[i] <= kj[i] * 1.01 and h[i] >= kj[i] * 0.99) or abs(c[i] / kj[i] - 1) <= 0.03
                return c[i] / kj[i] - 1, bool(ov)
            k3, ov3 = kjd(e3)
            k4, ov4 = kjd(e3 + 1) if L >= 4 else (np.nan, None)
            k5, ov5 = kjd(e3 + 2) if L >= 5 else (np.nan, None)
            rows.append(dict(
                src=src, code=code, base_i=b, s=s, streak=L,
                base_date=str(d[b])[:10], d3_date=str(d[e3])[:10], d_plus=e3 - b,
                base_amt=amt[b], base_rel=amt[b] / amt20[b] if amt20[b] > 0 else np.nan,
                base_chg=c[b] / pc[b] - 1,
                above3=bool(c[e3] > e20[e3]) if not np.isnan(e20[e3]) else None,
                above4=bool(c[e3 + 1] > e20[e3 + 1]) if L >= 4 and not np.isnan(e20[e3 + 1]) else None,
                gap20_3=c[e3] / e20[e3] - 1,
                nh52=nh52, nath=nath, peak_to_d3=c[e3] / peak - 1, base_to_d3=c[e3] / c[b] - 1,
                kj3=k3, ov3=ov3, kj4=k4, ov4=ov4, kj5=k5, ov5=ov5,
                ov_any=bool(any(z for z in [ov3, ov4, ov5] if z)) if ov3 is not None else None,
            ))
    return pd.DataFrame(rows)


def run_grid(ep, G):
    out = []
    for k, e in ep.iterrows():
        x = G[e.code]
        arr = [x[c] for c in "ohlc"]
        for en_name, en in ENTRIES.items():
            if max(en) > 3 and e.streak < min(en):
                continue
            for sl in SLS:
                r = simulate(*arr, int(e.s), entries=en, sl=sl)
                if r is None:
                    continue
                out.append(dict(ep=k, en=en_name, sl=sl if sl else 0, ret=r["ret"], n_buy=r["n_buy"],
                                last=r["last"], mfe=r["mfe_after_halt"], halt_ret=r["halt_ret"], mae=r["mae"],
                                open_end=r["open_end"]))
    return pd.DataFrame(out)


def arrays(px):
    return {c: {k: x[k].to_numpy(float) for k in "ohlc"} | {"date": x.date.dt.strftime("%Y-%m-%d").to_numpy(),
                                                            "v": x.v.to_numpy(float)}
            for c, x in px.groupby("code", sort=False)}


if __name__ == "__main__":
    pxA, namesA = load_A()
    first = pxA.groupby("code").date.min()
    newA = set(first[first > pd.Timestamp("2026-06-01")].index)
    pxA = pxA[~pxA.code.isin(newA)]
    epA = episodes(pxA, "A", 100, date_from="2026-07-01", ath_ok=False)
    epA["name"] = epA.code.map(namesA)
    epA = epA[~epA.name.fillna("").str.contains("스팩")]
    GA = arrays(pxA)
    gA = run_grid(epA, GA)
    epA.to_csv(OUT / "ep_A.csv")
    gA.to_csv(OUT / "grid_A.csv.gz", index=False)
    print("A", len(epA), len(gA))

    pxB, namesB = load_B()
    epB = episodes(pxB, "B", 30, date_from="2006-01-01")
    epB["name"] = epB.code.map(namesB)
    GB = arrays(pxB)
    gB = run_grid(epB, GB)
    epB.to_csv(OUT / "ep_B.csv")
    gB.to_csv(OUT / "grid_B.csv.gz", index=False)
    print("B", len(epB), len(gB))
