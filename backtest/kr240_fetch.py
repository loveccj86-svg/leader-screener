"""국장 60분봉(야후, 최근 730일)을 받아 240분봉(09:00~13:00, 13:00~15:30)으로 묶어 저장
- 대상: kr240_codes.csv (2023년 11월 이후 20일 평균 거래대금 10억 원을 넘은 적 있는 종목)
- 사용: python kr240_fetch.py <조각 번호> <조각 수>
- results_kr240/b_<번호>.parquet : tk, t(봉 시작, 한국 시간), OHLCV, last(그 봉에 든 마지막 60분봉 시각)
- 야후 분봉에는 장 끝 30분이 빠질 수 있어 분석할 때 일봉 종가·거래량으로 채운다"""
import sys
import time
from pathlib import Path
import pandas as pd
import yfinance as yf

B = Path(__file__).parent
OUT = B / "results_kr240"
KW = dict(group_by="ticker", threads=4, progress=False, period="730d", interval="60m", auto_adjust=False, prepost=False)


def bars(x):
    """60분봉 한 종목 → 240분봉"""
    x = x.dropna(subset=["Close"])
    if x.empty:
        return None
    t = x.index.tz_convert("Asia/Seoul").tz_localize(None)
    b = t.normalize() + pd.to_timedelta([9 if h < 13 else 13 for h in t.hour], unit="h")
    g = x.assign(b=b, last=t.hour * 60 + t.minute).groupby("b")
    return g.agg(Open=("Open", "first"), High=("High", "max"), Low=("Low", "min"), Close=("Close", "last"), Volume=("Volume", "sum"), last=("last", "max"))


def fetch(tks, chunk, pause):
    fr, miss = [], []
    for i in range(0, len(tks), chunk):
        part = tks[i:i + chunk]
        d = yf.download(part, **KW)
        for t in part:
            try:
                g = bars(d[t])
            except KeyError:
                g = None
            if g is None:
                miss.append(t)
                continue
            g = g.rename_axis("t").reset_index()
            g.insert(0, "tk", t)
            fr.append(g)
        print(i, len(fr), "miss", len(miss), flush=True)
        time.sleep(pause)
    return fr, miss


def main():
    k, n = int(sys.argv[1]), int(sys.argv[2])
    c = pd.read_csv(B / "kr240_codes.csv", dtype=str)
    tks = (c.code + "." + c.sfx).tolist()[k::n]
    fr, miss = fetch(tks, 20, 8)
    if miss:
        time.sleep(60)
        f2, miss = fetch(miss, 10, 15)
        fr += f2
    a = pd.concat(fr, ignore_index=True)
    a["tk"] = a.tk.astype("category")
    for q in ("Open", "High", "Low", "Close", "Volume"):
        a[q] = a[q].astype("float32")
    a["last"] = a["last"].astype("int16")
    OUT.mkdir(exist_ok=True)
    a.to_parquet(OUT / f"b_{k}.parquet", compression="zstd", index=False)
    print("rows", len(a), "tickers", a.tk.nunique(), a.t.min(), a.t.max(), "missing", miss)


if __name__ == "__main__":
    main()
