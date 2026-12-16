"""직전 주도주 반토막 백테스트용 미국 대형주 장기 일봉 수집 (GitHub Actions).

유니버스 = 현재 S&P500 + 나스닥100 + 과거 주도주 후보(직접 지정) + 지수.
yfinance 수정주가, 1985-01-01부터. → results_lh/px.csv.gz (t,d,c,v)
한계: 상장폐지 종목(루슨트·노텔·월드컴·엔론 등)은 야후에 없어 빠진다.
"""
import io
from pathlib import Path

import pandas as pd
import requests
import yfinance as yf

OUT = Path(__file__).parent / "results_lh"
OUT.mkdir(exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}


def wiki(url, col):
    try:
        t = requests.get(url, headers=UA, timeout=30).text
        for df in pd.read_html(io.StringIO(t)):
            if col in df.columns:
                return [str(s).replace(".", "-") for s in df[col]]
    except Exception as e:  # noqa: BLE001
        print("wiki fail", url, e)
    return []


sp = wiki("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies", "Symbol")
nd = wiki("https://en.wikipedia.org/wiki/Nasdaq-100", "Ticker")
EXTRA = """CSCO INTC QCOM NOK ORCL MSFT AAPL AMZN EBAY NFLX META TSLA PYPL ZM AIG C BAC GE NVDA AMD MU
BIDU BABA JD PDD NIO SHOP SQ XYZ ROKU MRNA PTON DOCU CRWD SNOW TWLO OKTA DDOG NET U PLTR COIN HOOD RIVN LCID
SNAP PINS UBER LYFT ABNB DASH ETSY W CHWY BYND SPOT SE MELI TTD ZS MDB TEAM HUBS ENPH SEDG FSLR RUN
BBY QCOM JNPR VIAV CIEN TXN ADBE CRM NOW INTU AMAT LRCX KLAC ASML TSM AVGO SMCI ARM CRWV DELL HPQ HPE IBM
XRX MOT MSI ERIC BB GRMN LULU CMG SBUX NKE DIS BA GS MS WFC JPM FNMA FMCC MBI ABK WM CFC LEH BSC
FCX X CLF AA VALE RIG SLB HAL CHK APA DVN OXY XOM CVX COP MRO
PFE MRK BMY LLY ABBV AMGN GILD BIIB CELG REGN VRTX ILMN ISRG DXCM ALGN TDOC EXAS
GME AMC BBBY KR WMT TGT COST HD LOW M JCP SHLD GPS ANF
YHOO AOL TWX CMCSA T VZ LUMN CTL S TMUS
BLK SCHW AXP V MA FISV FI GPN
UAL DAL AAL LUV CCL RCL NCLH BKNG EXPE TRIP MAR
KO PEP MO PM MCD YUM
SIRI TIVO PALM RIMM AABA QQQ SPY""".split()
ticks = sorted(set(sp) | set(nd) | set(EXTRA) | {"^GSPC", "^IXIC", "^NDX"})
print("tickers", len(ticks), "sp", len(sp), "ndx", len(nd))
frames = []
for i in range(0, len(ticks), 80):
    chunk = ticks[i:i + 80]
    try:
        d = yf.download(chunk, start="1985-01-01", auto_adjust=True, group_by="ticker", threads=True, progress=False)
    except Exception as e:  # noqa: BLE001
        print("dl fail", i, e)
        continue
    for t in chunk:
        try:
            x = d[t].dropna(subset=["Close"]).reset_index()
        except KeyError:
            continue
        if x.empty:
            continue
        x = x.rename(columns={x.columns[0]: "d", "Close": "c", "Volume": "v", "Low": "l", "High": "h"})[["d", "h", "l", "c", "v"]]
        x["t"] = t
        frames.append(x)
    print(i + len(chunk), len(ticks), flush=True)
px = pd.concat(frames)
px["d"] = pd.to_datetime(px["d"]).dt.strftime("%Y-%m-%d")
for k in ["h", "l", "c"]:
    px[k] = px[k].astype("float32").round(4)
px[["t", "d", "h", "l", "c", "v"]].to_csv(OUT / "px.csv.gz", index=False)
print("saved tickers", px.t.nunique(), "rows", len(px))
