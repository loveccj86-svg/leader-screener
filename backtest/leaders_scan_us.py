"""미국 S&P500·나스닥100·S&P400·S&P600 (현재 구성) 2009년 이후 주도주 구간 스캔.
2년 안 3배 이상 & S&P500 대비 2.5배 이상 & 고점 전 20일 거래대금 중위수 >= $50M"""
import io, sys, time
from pathlib import Path
import pandas as pd, requests, yfinance as yf
sys.path.insert(0, str(Path(__file__).parent))
import leaders_scan as L

L.MULT, L.WEEKS = 3.0, 104
L.LIMIT_FN = lambda idx: 0.6   # 미국: 하루 ±60% 넘으면 데이터 오류 의심
OUT = Path(__file__).parent / "results_leaders"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36"}


def wiki(url, col_opts):
    html = requests.get(url, headers=UA, timeout=30).text
    for t in pd.read_html(io.StringIO(html)):
        for c in col_opts:
            if c in t.columns:
                nm = next((x for x in ["Security", "Company", "Name"] if x in t.columns), c)
                return list(zip(t[c].astype(str), t[nm].astype(str)))
    return []


def main():
    u = {}
    for url, idx in [("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies", "SP500"),
                     ("https://en.wikipedia.org/wiki/Nasdaq-100", "NDX"),
                     ("https://en.wikipedia.org/wiki/List_of_S%26P_400_companies", "SP400"),
                     ("https://en.wikipedia.org/wiki/List_of_S%26P_600_companies", "SP600")]:
        try:
            rows = wiki(url, ["Symbol", "Ticker", "Ticker symbol"])
            print(idx, len(rows))
            for s, n in rows:
                u.setdefault(s.replace(".", "-").strip(), (n, idx))
        except Exception as e:  # noqa: BLE001
            print("wiki fail", idx, e)
    syms = sorted(u)
    bench = yf.Ticker("^GSPC").history(start="2008-06-01", auto_adjust=True)
    bench.index = bench.index.tz_localize(None)
    rows = []
    for i in range(0, len(syms), 100):
        chunk = syms[i:i + 100]
        for a in range(3):
            try:
                data = yf.download(chunk, start="2009-01-01", auto_adjust=True, group_by="ticker", threads=True, progress=False)
                break
            except Exception as e:  # noqa: BLE001
                print("retry", e); time.sleep(5)
        for s in chunk:
            try:
                d = data[s].dropna(subset=["Close"])
            except KeyError:
                continue
            d = d[(d.Open > 0) & (d.Volume > 0)]
            if len(d) < 150:
                continue
            d.index = pd.to_datetime(d.index).tz_localize(None)
            for ep in L.episodes(d, bench):
                rows.append(dict(ticker=s, name=u[s][0], index=u[s][1], **ep))
        print(f"{i + len(chunk)}/{len(syms)} episodes {len(rows)}")
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "us_scan_all.csv", index=False, encoding="utf-8-sig")
    ok = df[(df.rel >= 2.5) & (df.amt_eok >= 50e6 / 1e8)].sort_values("trough")   # amt_eok 단위 = 1e8 달러
    ok.to_csv(OUT / "us_scan_leaders.csv", index=False, encoding="utf-8-sig")
    print("passed", len(ok))


if __name__ == "__main__":
    main()
