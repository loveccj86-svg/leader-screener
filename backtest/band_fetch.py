"""밴드매매(볼밴+엔벨 하단 / 240분봉 RSI·MFI) 백테스트용 미국 데이터 수집
- 대상: 2009년 이후 S&P 500에 한 번이라도 들어 있던 종목(현재 야후에 남아 있는 것) + 나스닥100 + 관심 ETF
- results_band/d_*.parquet : 일봉(수정주가, 2008~)
- results_band/h_*.parquet : 60분봉(정규장, 최근 730일, 시각은 뉴욕 시간) → 240분봉은 분석 때 합성
- results_band/sp500_hist.csv : 날짜별 S&P 500 구성 종목 (fja05680/sp500, 생존편향 줄이기용)"""
import re
import subprocess
import sys
import time
from pathlib import Path
import pandas as pd
import yfinance as yf

B = Path(__file__).parent
OUT = B / "results_band"; OUT.mkdir(exist_ok=True)
ETF = "SPY QQQ SOXX SMH SOXL SOXS TQQQ SQQQ QLD TSLL IWM DIA XLF XLE XLK XLV KRE HYG SCHD RSP GDX VOO".split()
EXTRA = """OUST ONDS CEG TEM SDGR NTAP GAP RL XOM CF HII LMT HOG SPOT PLTR TSLA NVDA LITE AXTI FRO V MA LLY BE MU INTC NBIS
RKLB LEN PM PSX ASTS CELH NVTS VKTX UWMC IONQ COIN HOOD MSTR SOFI AFRM SHOP MELI ARM CRWD NET DDOG SNOW APP UBER ABNB""".split()


def members():
    subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/fja05680/sp500", "/tmp/sp500"], check=True)
    c = sorted(Path("/tmp/sp500").glob("*Historical Components*.csv"))
    best = None
    for x in c:
        d = pd.read_csv(x)
        print(x.name, len(d), d.date.min(), d.date.max())
        if best is None or d.date.max() > best.date.max():
            best = d
    best.to_csv(OUT / "sp500_hist.csv", index=False)
    s = set()
    for t in best[best.date >= "2009-01-01"].tickers:
        s |= {re.sub(r"-\d{6}$", "", k).replace(".", "-") for k in t.split(",")}
    return s


def topup():
    """60분봉이 야후 접속 제한으로 빠진 종목만 다시 받아 h_x*.parquet 로 저장 (천천히)"""
    import glob
    have = lambda k: {t for f in glob.glob(str(OUT / f"{k}_*.parquet")) for t in pd.read_parquet(f, columns=["tk"]).tk.unique()}
    last = pd.concat([pd.read_parquet(f, columns=["tk", "t"]) for f in glob.glob(str(OUT / "d_*.parquet"))]).groupby("tk", observed=True).t.max()
    live = set(last[last >= last.max() - pd.Timedelta(days=5)].index)
    tks = sorted(live - have("h"))
    print("topup", len(tks))
    grab(tks, "hx", chunk=20, pause=25, period="730d", interval="60m", auto_adjust=False, prepost=False)


def grab(tks, name, chunk=60, pause=0, **kw):
    fr, miss = [], []
    for i in range(0, len(tks), chunk):
        part = tks[i:i + chunk]
        d = yf.download(part, group_by="ticker", threads=4, progress=False, **kw)
        time.sleep(pause)
        for t in part:
            try:
                x = d[t].dropna(subset=["Close"])
            except KeyError:
                x = pd.DataFrame()
            if x.empty:
                miss.append(t); continue
            ix = x.index
            if ix.tz is not None:
                ix = ix.tz_convert("America/New_York").tz_localize(None)
            y = x[["Open", "High", "Low", "Close", "Volume"]].astype("float32").round(4)
            y.insert(0, "t", ix); y.insert(0, "tk", t)
            fr.append(y.reset_index(drop=True))
        print(name, i, len(fr), "miss", len(miss), flush=True)
    a = pd.concat(fr, ignore_index=True)
    a["tk"] = a.tk.astype("category")
    k = 4
    names = sorted(a.tk.unique())
    for j in range(k):
        a[a.tk.isin(names[j::k])].to_parquet(OUT / f"{name}_{j}.parquet", compression="zstd", index=False)
    print(name, "rows", len(a), "tickers", len(names), a.t.min(), a.t.max(), "missing", miss)


def main():
    s = members()
    ndx = set(pd.read_csv(B.parent / "NASDAQ100.csv").code.str.strip())
    tks = sorted(s | ndx | set(ETF) | set(EXTRA))
    print("tickers", len(tks))
    grab(tks, "d", start="2008-01-01", interval="1d", auto_adjust=True)
    grab(tks, "h", period="730d", interval="60m", auto_adjust=False, prepost=False)


if __name__ == "__main__":
    topup() if (OUT / "h_0.parquet").exists() and "all" not in sys.argv else main()
