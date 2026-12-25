"""차트 모아보기 2: 종목·지수의 상장 뒤 전체 일봉을 받는다 (GitHub Actions 전용, main 의 screener 패키지를 쓴다)

python backtest/cv2_fetch.py <main 체크아웃 폴더>
- 종목 코드: backtest/cv2_codes.txt (한 줄에 하나)
- 결과: backtest/results_cv2/base/<코드>.json = 받은 때까지의 전체, tail.json = base 뒤에 이어 붙일 최근 봉
- 수정주가가 바뀌면(증자·분할) 그 종목의 base 를 새로 쓴다
"""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from screener import theme_live as TL
from screener.prices import naver_daily

H = Path(__file__).resolve().parent
OUT = H / "results_cv2"
BASE = OUT / "base"
BASE.mkdir(parents=True, exist_ok=True)
KEEP = 10            # base 에 넣지 않는 최근 봉 수 (공식 고가·저가로 며칠 뒤 바뀔 수 있음)
codes = [x.strip() for x in (H / "cv2_codes.txt").read_text().split() if x.strip()]
last = TL.last_closed_day()
krx = TL.official(set(codes), True, datetime.fromisoformat(last).date())


def one(code):
    ix = code in ("KOSPI", "KOSDAQ")
    d = None
    for n in range(3):
        try:
            d = naver_daily(code, count=12000)
            if d is not None and len(d):
                break
        except Exception as e:  # noqa: BLE001
            err = e
        time.sleep(3)
    d = d[d.index <= last]
    d = d[(d["Volume"] > 0) | (d["High"] > d["Low"])]
    rd = (lambda x: round(float(x), 2)) if ix else (lambda x: int(round(float(x))))
    s = {"t": [i.strftime("%Y-%m-%d") for i in d.index]}
    for k, c in (("o", "Open"), ("h", "High"), ("l", "Low"), ("c", "Close"), ("v", "Volume")):
        s[k] = [rd(x) for x in d[c]]
    if not ix:
        TL.fix_hl(s, None, TL.finished(code, s, krx))
    return s


def run(code):
    try:
        s = one(code)
    except Exception as e:  # noqa: BLE001
        return code, None, None, f"{type(e).__name__} {e}"
    f = BASE / f"{code}.json"
    a, note = None, "그대로"
    if f.exists():
        b = json.loads(f.read_text())
        m = dict(zip(s["t"], s["c"]))
        n = len(b["t"])
        same = all(abs(m.get(t, 0) / c - 1) < 0.003 for t, c in list(zip(b["t"], b["c"]))[-250:])
        if same and b["t"][-1] in m and len(s["t"]) - s["t"].index(b["t"][-1]) < 250:
            a = s["t"].index(b["t"][-1]) + 1
    if a is None:
        a = max(1, len(s["t"]) - KEEP)
        f.write_text(json.dumps({k: v[:a] for k, v in s.items()}, separators=(",", ":")))
        note = "전체 새로"
    return code, {k: v[a:] for k, v in s.items()}, len(s["t"]), f"{note} {s['t'][0]}~{s['t'][-1]} 종가 {s['c'][-1]}"


tail, bad = {}, []
with ThreadPoolExecutor(6) as p:
    for code, t, n, msg in p.map(run, codes):
        print(code, n, msg)
        if t is None:
            bad.append(code)
        else:
            tail[code] = t
(OUT / "tail.json").write_text(json.dumps({"last": last, "made": datetime.now(TL.KST).strftime("%Y-%m-%d %H:%M"), "bad": bad, "s": tail}, ensure_ascii=False, separators=(",", ":")))
print("실패", bad)
