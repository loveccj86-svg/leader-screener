"""5분봉을 어디서 언제까지 받을 수 있는지 확인 (GitHub Actions 전용)"""
import json, time
from pathlib import Path
import requests, yfinance as yf
O = Path(__file__).resolve().parent / "results_m5"; O.mkdir(exist_ok=True)
L = []
def log(*a): print(*a); L.append(" ".join(map(str, a)))
UA = {"User-Agent": "Mozilla/5.0"}
for t in ("053800.KQ", "009150.KS", "028050.KS"):
    try:
        d = yf.download(t, period="60d", interval="5m", auto_adjust=False, progress=False)
        log("yahoo", t, len(d), d.index[0] if len(d) else "", d.index[-1] if len(d) else "")
        if len(d):
            x = d.tail(3); log(x.to_csv())
            log("bars/day", d.groupby(d.index.date).size().tail(6).to_dict())
    except Exception as e: log("yahoo", t, repr(e))
U = ["https://api.stock.naver.com/chart/domestic/item/053800/minute5?startDateTime=20261201090000&endDateTime=20261224160000",
 "https://api.stock.naver.com/chart/domestic/item/053800/minute5?startDateTime=20260601090000&endDateTime=20260605160000",
 "https://api.stock.naver.com/chart/domestic/item/053800/minute?startDateTime=20261214090000&endDateTime=20261215160000",
 "https://api.stock.naver.com/chart/domestic/item/053800/minute?startDateTime=20260601090000&endDateTime=20260602160000",
 "https://fchart.stock.naver.com/siseJson.naver?symbol=053800&requestType=1&startTime=20260601&endTime=20261224&timeframe=minute5",
 "https://fchart.stock.naver.com/siseJson.naver?symbol=053800&requestType=1&startTime=20260601&endTime=20261224&timeframe=minute"]
for u in U:
    try:
        r = requests.get(u, headers=UA, timeout=20); log("naver", r.status_code, len(r.text), u[8:], "\n ", r.text[:260].replace("\n", " "), "...", r.text[-160:].replace("\n", " "))
    except Exception as e: log("naver", u, repr(e))
    time.sleep(1)
H = {**UA, "Referer": "https://finance.daum.net/quotes/A053800"}
for u in ("https://finance.daum.net/api/charts/A053800/5/minutes?limit=200&adjusted=true",
          "https://finance.daum.net/api/charts/A053800/5/minutes?limit=200&adjusted=true&to=2026-10-01T15%3A30%3A00.000%2B0900",
          "https://finance.daum.net/api/charts/A053800/5/minutes?limit=200&adjusted=true&to=2026-03-02T15%3A30%3A00.000%2B0900"):
    try:
        r = requests.get(u, headers=H, timeout=20); log("daum", r.status_code, len(r.text), u[8:], "\n ", r.text[:300], "...", r.text[-300:])
    except Exception as e: log("daum", u, repr(e))
    time.sleep(1)
(O / "probe.txt").write_text("\n".join(L))
