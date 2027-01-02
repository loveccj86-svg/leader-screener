"""관심종목 코인: 상장 뒤 전체 일봉을 받는다 (GitHub Actions 전용). python backtest/cv2coin_fetch.py
- 코드: cv2coin_codes.txt ("받는 곳 거래소코드 화면코드"). 받는 곳은 binance(공개 시세 주소)·coinbase. 바이비트는 미국 서버에서 막혀 못 받는다
- 하루는 세계 표준시 자정(한국 오전 9시)에 바뀐다(트레이딩뷰와 같음). 아직 안 끝난 오늘 봉도 받은 때까지의 값으로 넣는다
- 결과: results_coin/base/<코드>.json + tail.json (cv2us_fetch.py와 같은 형식)"""
import json, time, urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
H = Path(__file__).resolve().parent; OUT = H / "results_coin"; BASE = OUT / "base"; BASE.mkdir(parents=True, exist_ok=True)
DAY = 86400; now = int(time.time())
def get(u):
    for i in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))
        except Exception as e: er = e; time.sleep(3)
    raise er
def binance(sym):
    R, s = {}, 0
    while True:
        a = get(f"https://data-api.binance.vision/api/v3/klines?symbol={sym}&interval=1d&limit=1000&startTime={s}")
        for x in a: R[x[0] // 1000] = [float(v) for v in x[1:6]]
        if len(a) < 1000: return R
        s = a[-1][0] + 1
def coinbase(sym):
    R, e = {}, now
    while True:
        f = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        a = get(f"https://api.exchange.coinbase.com/products/{sym}/candles?granularity=86400&start={f(e - 290 * DAY)}&end={f(e)}")
        if not a: return R
        for t, l, h, o, c, v in a: R[t] = [o, h, l, c, v]
        e -= 290 * DAY; time.sleep(.4)
tail, bad = {}, []
for ln in (H / "cv2coin_codes.txt").read_text().splitlines():
    if not ln.strip(): continue
    src, sym, code = ln.split()
    try: R = {"binance": binance, "coinbase": coinbase}[src](sym); K = sorted(R); assert K
    except Exception as e: print(code, type(e).__name__, e); bad.append(code); continue
    s = {"t": [datetime.fromtimestamp(k, timezone.utc).strftime("%Y-%m-%d") for k in K]}
    for i, q in enumerate("ohlc"): s[q] = [round(R[k][i], 2 if R[k][i] >= 20 else 6) for k in K]
    s["v"] = [round(R[k][4]) for k in K]
    p, a = BASE / f"{code}.json", None
    if p.exists():
        b = json.loads(p.read_text())
        if b["t"] == s["t"][:len(b["t"])] and len(s["t"]) - len(b["t"]) < 250: a = len(b["t"])
    if a is None: a = max(1, len(K) - 10); p.write_text(json.dumps({k: v[:a] for k, v in s.items()}, separators=(",", ":")))
    tail[code] = {k: v[a:] for k, v in s.items()}; print(code, len(K), s["t"][0], s["t"][-1], s["c"][-1])
made = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M")
(OUT / "tail.json").write_text(json.dumps({"made": made, "bad": bad, "s": tail}, separators=(",", ":"))); print("실패", bad)
