"""기준봉 종목 모아보기: 종목·지수의 최근 약 5년 일봉을 받는다 (GitHub Actions 전용, main 의 screener 패키지를 쓴다)
python backtest/gjb_fetch.py <main 체크아웃 폴더>  → backtest/results_gjb/day.json.gz
종목 코드는 backtest/gjb_codes.txt (한 줄에 하나)"""
import gzip, json, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from screener import theme_live as TL
from screener.prices import naver_daily, naver_prev_close, naver_regular_close

H = Path(__file__).resolve().parent
OUT = H / "results_gjb"
OUT.mkdir(exist_ok=True)
codes = [x.strip() for x in (H / "gjb_codes.txt").read_text().split() if x.strip()]
NAME = codes.pop(0)[4:] if codes[0].startswith("OUT=") else "day"   # 첫 줄 OUT=이름 이면 그 이름으로 따로 저장
last = TL.last_closed_day()
krx = TL.official(set(codes), True, datetime.fromisoformat(last).date())


def new_code_close(d, code):
    """영문이 섞인 새 코드는 시간외 종가가 남으므로 정규장 종가로 바꾼다"""
    pc = naver_prev_close(code, len(d) + 2)
    for i in range(len(d)):
        k = pc.get(d.index[i + 1], (0, 0))[1] if i + 1 < len(d) else naver_regular_close(code, d.index[-1])
        if k and abs(k / d["Close"].iloc[i] - 1) < 0.1:
            d.iloc[i, d.columns.get_loc("Close")] = k
    return d


def one(code):
    ix, d, err = code in ("KOSPI", "KOSDAQ"), None, None
    for _ in range(3):
        try:
            d = naver_daily(code, count=1250)
            if d is not None and len(d):
                break
        except Exception as e:  # noqa: BLE001
            err = e
        time.sleep(3)
    if d is None:
        return code, None, str(err)
    try:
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
        return code, s, "ok"
    except Exception as e:  # noqa: BLE001
        return code, None, f"{type(e).__name__} {e}"


S, bad = {}, []
with ThreadPoolExecutor(6) as p:
    for c, s, m in p.map(one, codes):
        if s:
            S[c] = s
        else:
            bad.append(c)
            print(c, m)
(OUT / f"{NAME}.json.gz").write_bytes(gzip.compress(json.dumps({"last": last, "made": datetime.now(TL.KST).strftime("%Y-%m-%d %H:%M"), "bad": bad, "s": S}, separators=(",", ":")).encode(), 9, mtime=0))
print("종목", len(S), "실패", bad, last)
