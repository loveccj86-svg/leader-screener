"""네이버 일봉은 최근 3,000봉까지만 온다. 그보다 앞의 일봉을 KRX 연도별 묶음(1995년부터)과 지수 자료에서 한 번만 만들어 둔다.

결과: backtest/results_cv2/old/<코드>.json (수정주가. 쓰는 쪽에서 겹치는 날의 종가 비율로 단위를 맞춘다)
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

H = Path(__file__).resolve().parent
OUT = H / os.environ.get("CV2_OUT", "results_cv2")
YEAR = os.environ.get("CV2_YEAR", "https://raw.githubusercontent.com/Horororong/quant-marcap-runner/HEAD/data/krx_equities/yearly/marcap-{}.parquet")


def dump(code, d, nd):
    f = (lambda x: round(float(x), nd)) if nd else (lambda x: int(round(float(x))))
    o = {"t": [i.strftime("%Y-%m-%d") for i in d.index]}
    for k, c in zip("ohlcv", ("Open", "High", "Low", "Close", "Volume")):
        o[k] = [f(x) if k != "v" else int(x) for x in d[c].fillna(0)]
    (OUT / "old").mkdir(exist_ok=True)
    (OUT / "old" / f"{code}.json").write_text(json.dumps(o, separators=(",", ":")))
    print("옛 자료", code, len(d), o["t"][:1], "~", o["t"][-1:])


def index(code, end):
    best = None
    y = {"KOSPI": "^KS11", "KOSDAQ": "^KQ11"}[code]
    c = pd.read_csv(H / "results_idx" / "idx_daily.csv")
    c = c[c.tk == y].assign(date=lambda x: pd.to_datetime(x.date)).set_index("date")
    cand = [("csv", c)]
    try:
        import FinanceDataReader as fdr
        for s in ({"KOSPI": "KS11", "KOSDAQ": "KQ11"}[code], y):
            for st in ("1980-01-01", "1996-01-01"):
                try:
                    cand.append((s, fdr.DataReader(s, st, "2015-06-30")))
                except Exception as e:  # noqa: BLE001
                    print("  지수", s, st, type(e).__name__, str(e)[:80])
    except ImportError:
        pass
    for n, x in cand:
        if len(x):
            print("  지수 후보", code, n, x.index[0], len(x))
            if best is None or x.index[0] < best.index[0]:
                best = x
    # 같은 출처 하나로만 잇는다
    best = best[(best.Close > 0) & (best.index <= end)]
    for k in ("Open", "High", "Low"):
        best[k] = best[k].where(best[k] > 0, best.Close)
    dump(code, best, 2)


def make(need):
    """need = {코드: 네이버 자료의 첫날}"""
    stocks = {}
    for c, s in need.items():
        (index(c, pd.Timestamp(s) + pd.Timedelta(days=40)) if c in ("KOSPI", "KOSDAQ") else stocks.update({c: pd.Timestamp(s)}))
    if not stocks:
        return
    last = max(stocks.values()) + pd.Timedelta(days=40)
    parts = []
    for y in range(1995, last.year + 1):
        x = pd.read_parquet(YEAR.format(y), columns=["Date", "Code", "Open", "High", "Low", "Close", "Volume", "Changes"])
        parts.append(x[x.Code.astype(str).isin(stocks)])
    d = pd.concat(parts, ignore_index=True)
    d["Code"], d["Date"] = d.Code.astype(str), pd.to_datetime(d.Date)
    for c, g in d.groupby("Code"):
        g = g[(g.Date <= stocks[c] + pd.Timedelta(days=40)) & (g.Close > 0) & (g.Volume > 0)].drop_duplicates("Date").sort_values("Date").set_index("Date")
        if len(g) < 5:                      # 그때 막 상장한 종목. 다시 찾지 않게 빈 파일을 남긴다
            dump(c, pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"], index=pd.DatetimeIndex([])), 2)
            continue
        C = g.Close.astype(float)
        f = ((C - g.Changes.astype(float)) / C.shift(1)).fillna(1.0)     # 기준가 ÷ 전날 종가 = 그날의 증자·분할 계수
        f = f.where((f - 1).abs() > .004, 1.0)
        cf = f.cumprod()
        a = cf.iloc[-1] / cf
        o = pd.DataFrame({k: g[k].astype(float) for k in ("Open", "High", "Low")})
        for k in o:
            o[k] = o[k].where(o[k] > 0, C) * a
        o["Close"] = C * a
        o["Volume"] = g.Volume / a
        dump(c, o, 2)
    print("계수 큰 날", {c: int(((g.Close - g.Changes) / g.Close.shift(1) - 1).abs().gt(.004).sum()) for c, g in d.sort_values("Date").groupby("Code")})


if __name__ == "__main__":
    make(dict(a.split("=") for a in sys.argv[1:]))
