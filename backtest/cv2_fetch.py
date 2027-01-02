"""차트 모아보기 2: 종목·지수의 상장 뒤 전체 일봉을 받는다 (GitHub Actions 전용, main 의 screener 패키지를 쓴다)

python backtest/cv2_fetch.py <main 체크아웃 폴더>
- 종목 코드: backtest/cv2_codes.txt (한 줄에 하나)
- 결과: backtest/results_cv2/base/<코드>.json = 받은 때까지의 전체, tail.json = base 뒤에 이어 붙일 최근 봉
- 수정주가가 바뀌면(증자·분할) 그 종목의 base 를 새로 쓴다
"""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from screener import theme_live as TL
from screener.prices import naver_daily, naver_prev_close, naver_regular_close

H = Path(__file__).resolve().parent
OUT = H / os.environ.get("CV2_OUT", "results_cv2")   # 전략 타점 칸은 results_cv2pick 에 따로 둔다
BASE = OUT / "base"
BASE.mkdir(parents=True, exist_ok=True)
KEEP = 10            # base 에 넣지 않는 최근 봉 수 (공식 고가·저가로 며칠 뒤 바뀔 수 있음)
codes = [x.strip() for x in (H / os.environ.get("CV2_CODES", "cv2_codes.txt")).read_text().split() if x.strip()]
last = TL.last_closed_day()
krx = TL.official(set(codes), True, datetime.fromisoformat(last).date())


def new_code_close(d, code):
    """영문이 섞인 새 코드(0091L0 등)는 krx_close_fix 가 건너뛰어 시간외 종가가 남는다 → 정규장 종가로 바꾼다"""
    pc = naver_prev_close(code, len(d) + 2)
    for i in range(len(d)):
        k = pc.get(d.index[i + 1], (0, 0))[1] if i + 1 < len(d) else naver_regular_close(code, d.index[-1])
        if k and abs(k / d["Close"].iloc[i] - 1) < 0.1:
            d.iloc[i, d.columns.get_loc("Close")] = k
    return d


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
    if not ix and not code.isdigit():
        d = new_code_close(d, code)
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
try:   # 시세 서버가 빈 값을 줄 때(1/2 토요일 밤) 앞서 받은 봉을 지우지 않는다
    prev = json.loads((OUT / "tail.json").read_text())["s"]
except Exception:  # noqa: BLE001
    prev = {}
with ThreadPoolExecutor(6) as p:
    for code, t, n, msg in p.map(run, codes):
        print(code, n, msg)
        if t is None:
            bad.append(code)
            if code in prev and (BASE / f"{code}.json").exists():
                tail[code] = prev[code]
        else:
            tail[code] = t
(OUT / "tail.json").write_text(json.dumps({"last": last, "made": datetime.now(TL.KST).strftime("%Y-%m-%d %H:%M"), "bad": bad, "s": tail}, ensure_ascii=False, separators=(",", ":")))
need = {c: json.loads((BASE / f"{c}.json").read_text())["t"] for c in codes if (BASE / f"{c}.json").exists()}
need = {c: t[0] for c, t in need.items() if len(t) > 2900 and not (OUT / "old" / f"{c}.json").exists()}
if need:
    import cv2_old
    cv2_old.make(need)
print("실패", bad)
