"""관심종목 미장: 종목·지수의 상장 뒤 전체 일봉을 야후에서 받는다 (GitHub Actions 전용)

python backtest/cv2us_fetch.py
- 코드: backtest/cv2us_codes.txt ("야후 코드 화면 코드" 한 줄에 하나)
- 결과: backtest/results_cv2us/base/<코드>.json = 받은 때까지의 전체, tail.json = base 뒤에 이어 붙일 최근 봉
- 분할만 반영한 가격(배당 반영 안 함, 트레이딩뷰 기본과 같음). 분할로 옛 가격이 바뀌면 base 를 새로 쓴다
"""
import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import yfinance as yf

H = Path(__file__).resolve().parent
OUT = H / os.environ.get("CV2_OUT", "results_cv2us")   # 전략 타점 칸은 results_cv2pick 에 따로 둔다
BASE = OUT / "base"
BASE.mkdir(parents=True, exist_ok=True)
KEEP = 10
START = "1962-01-01"  # 그 앞의 S&P 500은 시가·고가·저가가 없어 봉을 그릴 수 없다
now = datetime.now(ZoneInfo("America/New_York"))
# 정규장이 끝난 날까지만 쓴다 (마감 16:00 + 야후 지연 15분)
last = (now if (now.hour, now.minute) >= (16, 15) else now - timedelta(days=1)).strftime("%Y-%m-%d")


def one(y):
    err = None
    for _ in range(4):
        try:
            d = yf.Ticker(y).history(start=START, interval="1d", auto_adjust=False, actions=False, raise_errors=True)
            if len(d):
                break
        except Exception as e:  # noqa: BLE001
            err = e
        time.sleep(6)
    else:
        raise RuntimeError(f"못 받음 {err}")
    d = d[d.Close > 0]
    s = {"t": [i.strftime("%Y-%m-%d") for i in d.index]}
    n = sum(t <= last for t in s["t"])
    s["t"] = s["t"][:n]
    for k, c in zip("ohlc", ("Open", "High", "Low", "Close")):
        s[k] = [round(float(x), 2 if x >= 20 else 4) if x == x else 0 for x in d[c][:n]]
    s["v"] = [int(x) if x == x else 0 for x in d.Volume[:n]]
    return s


tail, bad = {}, []
for ln in (H / os.environ.get("CV2_CODES", "cv2us_codes.txt")).read_text().splitlines():
    if not ln.strip():
        continue
    y, code = ln.split()
    try:
        s = one(y)
    except Exception as e:  # noqa: BLE001
        print(code, type(e).__name__, e)
        bad.append(code)
        continue
    f, a = BASE / f"{code}.json", None
    if f.exists():
        b = json.loads(f.read_text())
        m = dict(zip(s["t"], s["c"]))
        if b["t"][-1] in m and all(abs(m.get(t, 0) / c - 1) < 0.003 for t, c in list(zip(b["t"], b["c"]))[-250:]):
            i = s["t"].index(b["t"][-1]) + 1
            a = i if len(s["t"]) - i < 250 else None
    if a is None:
        a = max(1, len(s["t"]) - KEEP)
        f.write_text(json.dumps({k: v[:a] for k, v in s.items()}, separators=(",", ":")))
    tail[code] = {k: v[a:] for k, v in s.items()}
    print(code, len(s["t"]), s["t"][0], s["t"][-1], s["c"][-1])
made = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M")
(OUT / "tail.json").write_text(json.dumps({"last": last, "made": made, "bad": bad, "s": tail}, separators=(",", ":")))
print("실패", bad)
