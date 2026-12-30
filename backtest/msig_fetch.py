"""지수 매수 자리 화면: 지수·코인·원자재·환율·ETF 일봉 (GitHub Actions 전용). 결과 backtest/results_msig/<코드>.json
분할만 반영한 가격. 아직 끝나지 않은 오늘 봉은 뺀다."""
import json
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import yfinance as yf

H = Path(__file__).resolve().parent
OUT = H / "results_msig"
OUT.mkdir(exist_ok=True)
CLOSE = {"SPX": 16.5, "IXIC": 16.5, "SOX": 16.5, "USD2X": 16.5, "N225": 16, "TWII": 14, "SSE": 16, "HSI": 17,
         "K122630": 16, "K233740": 16, "KS11": 16, "KQ11": 16}  # 거래소 현지 시각, 나머지는 하루가 지나야 끝난 봉
bad = []
for ln in (H / "msig_codes.txt").read_text().splitlines():
    if not ln.strip():
        continue
    y, code = ln.split()
    d = None
    for _ in range(4):
        try:
            d = yf.Ticker(y).history(start="1962-01-01", interval="1d", auto_adjust=False, actions=False, raise_errors=True)
            if len(d):
                break
        except Exception as e:  # noqa: BLE001
            print(code, type(e).__name__, e)
        time.sleep(6)
    if d is None or not len(d):
        bad.append(code)
        continue
    tz = str(d.index.tz)
    now = datetime.now(ZoneInfo(tz))
    d = d[(d.Close > 0) & (d.Open > 0) & (d.High > 0) & (d.Low > 0)]
    if d.index[-1].strftime("%Y-%m-%d") >= now.strftime("%Y-%m-%d") and now.hour + now.minute / 60 < CLOSE.get(code, 24):
        d = d[:-1]
    r = lambda x: round(float(x), 2 if x >= 20 else 4)
    s = {"t": [i.strftime("%Y-%m-%d") for i in d.index]}
    for k, c in zip("ohlc", ("Open", "High", "Low", "Close")):
        s[k] = [r(x) for x in d[c]]
    s["v"] = [int(x) if x == x else 0 for x in d.Volume]
    (OUT / f"{code}.json").write_text(json.dumps(s, separators=(",", ":")))
    print(code, tz, len(d), s["t"][0], s["t"][-1], s["c"][-1], "거래량0:", sum(v == 0 for v in s["v"]))
print("실패", bad)
