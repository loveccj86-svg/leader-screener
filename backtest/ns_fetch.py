"""새 테마 첫날 종가베팅 검증용 수집 (results_ns/).

1) 네이버 금융 테마 분류(테마명 -> 종목코드)  themes.csv
2) KRX 업종(FDR KRX-DESC)                       sector.csv
3) 최근 일봉(2026-10-01~, yfinance 수정주가) px_recent.parquet  — results_b4(~12/08)에 이어 붙임
4) 지수 KOSPI/KOSDAQ 2009~                        idx.csv
"""
from pathlib import Path
import re, time
import pandas as pd
import requests
import yfinance as yf

OUT = Path(__file__).parent / "results_ns"
OUT.mkdir(exist_ok=True)
H = {"User-Agent": "Mozilla/5.0"}

# 1) 네이버 테마
rows, seen = [], set()
for page in range(1, 15):
    r = requests.get(f"https://finance.naver.com/sise/theme.naver?&page={page}", headers=H, timeout=20)
    r.encoding = "euc-kr"
    found = re.findall(r'sise_group_detail\.naver\?type=theme&no=(\d+)">([^<]+)</a>', r.text)
    new = [(n, t) for n, t in found if n not in seen]
    if not new:
        break
    for no, name in new:
        seen.add(no)
        d = requests.get(f"https://finance.naver.com/sise/sise_group_detail.naver?type=theme&no={no}", headers=H, timeout=20)
        d.encoding = "euc-kr"
        codes = sorted(set(re.findall(r'/item/main\.naver\?code=(\d{6})', d.text)))
        for c in codes:
            rows.append({"theme_no": no, "theme": name.strip(), "code": c})
        time.sleep(0.25)
    print("theme page", page, len(seen), len(rows), flush=True)
pd.DataFrame(rows).to_csv(OUT / "themes.csv", index=False)

# 2) KRX 업종
try:
    import FinanceDataReader as fdr
    k = fdr.StockListing("KRX-DESC")
    print(k.columns.tolist())
    k.to_csv(OUT / "sector.csv", index=False)
except Exception as e:
    print("sector fail", e)

# 3) 최근 일봉
meta = pd.read_csv(Path(__file__).parent / "results_b4" / "meta.csv", dtype={"code": str})
try:
    import FinanceDataReader as fdr
    k = fdr.StockListing("KRX")
    col = "Code" if "Code" in k.columns else "Symbol"
    k = k[k["Market"].isin(["KOSPI", "KOSDAQ", "KOSDAQ GLOBAL"])].copy()
    k["code"] = k[col].astype(str).str.zfill(6)
    lst = k[["code", "Name", "Market"]].rename(columns={"Name": "name", "Market": "market"})
    lst.to_csv(OUT / "listing.csv", index=False)
except Exception as e:
    print("listing fail", e)
    lst = meta[["code", "name", "market"]]
lst = lst[lst.code.str.isdigit()]
tks = [c + (".KS" if m == "KOSPI" else ".KQ") for c, m in zip(lst.code, lst.market)]
frames = []
for i in range(0, len(tks), 150):
    ch = tks[i:i + 150]
    d = yf.download(ch, start="2026-10-01", auto_adjust=True, group_by="ticker", threads=True, progress=False)
    for t in ch:
        try:
            x = d[t].dropna(subset=["Close"]).reset_index()
        except KeyError:
            continue
        x = x.rename(columns={x.columns[0]: "date"})
        x = x[x.Volume > 0]
        if x.empty:
            continue
        x["date"] = pd.to_datetime(x["date"]).dt.tz_localize(None).dt.normalize()
        frames.append(pd.DataFrame({"code": t[:6], "date": x.date, "o": x.Open, "h": x.High, "l": x.Low,
                                    "c": x.Close, "v": x.Volume}))
    print("px", i + len(ch), len(tks), flush=True)
px = pd.concat(frames, ignore_index=True)
px.to_parquet(OUT / "px_recent.parquet", index=False)
print("recent", px.code.nunique(), px.date.max())

# 4) 지수
ix = []
for t in ["^KS11", "^KQ11"]:
    x = yf.download(t, start="2009-01-01", auto_adjust=True, progress=False)
    x.columns = [c[0] if isinstance(c, tuple) else c for c in x.columns]
    x = x.reset_index()
    x["tk"] = t
    ix.append(x[["tk", "Date", "Open", "High", "Low", "Close"]].rename(columns={"Date": "date"}))
pd.concat(ix).to_csv(OUT / "idx.csv", index=False)
print("done")
