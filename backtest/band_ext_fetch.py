"""밴드매매 재점검용: 정규장 밖(프리마켓·애프터마켓) 60분봉 수집
- 원작자가 보는 증권사 앱의 240분봉은 24시간(하루 6개)이라, 정규장만 묶은 240분봉(하루 2개)과 지표 값이 다르다
- results_band/hp_*.parquet : 04:00~09:30, 16:00~20:00 (뉴욕 시간) 60분봉만. 정규장 봉은 h_*.parquet 것을 쓴다"""
import glob
import sys
import time
from pathlib import Path
import pandas as pd
import yfinance as yf

OUT = Path(__file__).parent / "results_band"
KW = dict(group_by="ticker", threads=4, progress=False, period="730d", interval="60m", auto_adjust=False, prepost=True)


def fetch(tks, chunk, pause):
    fr, miss = [], []
    for i in range(0, len(tks), chunk):
        part = tks[i:i + chunk]
        d = yf.download(part, **KW)
        time.sleep(pause)
        for t in part:
            try:
                x = d[t].dropna(subset=["Close"])
            except KeyError:
                x = pd.DataFrame()
            if x.empty:
                miss.append(t)
                continue
            ix = x.index.tz_convert("America/New_York").tz_localize(None)
            m = ix.hour * 60 + ix.minute
            y = x[["Open", "High", "Low", "Close", "Volume"]].astype("float32").round(4)
            y.insert(0, "t", ix)
            y.insert(0, "tk", t)
            fr.append(y[(m < 570) | (m >= 960)].reset_index(drop=True))
        print(i, len(fr), "miss", len(miss), flush=True)
    return fr, miss


def main():
    tks = sorted({str(t) for f in glob.glob(str(OUT / "h_*.parquet")) + glob.glob(str(OUT / "hx_*.parquet")) for t in pd.read_parquet(f, columns=["tk"]).tk.unique()})
    if len(sys.argv) > 1:
        tks = sys.argv[1:]
    fr, miss = fetch(tks, 20, 20)
    if miss:
        time.sleep(120)
        f2, miss = fetch(miss, 10, 30)
        fr += f2
    a = pd.concat(fr, ignore_index=True)
    names = sorted(a.tk.unique())
    a["tk"] = a.tk.astype("category")
    for j in range(8):
        a[a.tk.isin(names[j::8])].to_parquet(OUT / f"hp_{j}.parquet", compression="zstd", index=False)
    print("rows", len(a), "tickers", len(names), a.t.min(), a.t.max(), "volume>0", (a.Volume > 0).mean(), "missing", miss)


if __name__ == "__main__":
    main()
