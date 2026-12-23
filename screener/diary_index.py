"""시황 일기용 지수 일봉 → docs/diary/index_daily.json

python -m screener.diary_index
- 코스피·코스닥·나스닥·S&P 500, 2010-01-01 부터 (야후)
- 코스피·코스닥의 최근 봉은 네이버 일봉으로 덮는다. 야후가 국장 지수를 며칠씩 안 주는 때가 있다 (2026-12-22·23)
- 기존 파일에 덮어 합침: 받은 날짜는 새 값으로, 못 받은 날짜는 예전 값 그대로
- 받기에 실패한 지수는 기존 값을 그대로 둔다 (파일을 지우지 않음). 야후·네이버 중 하나라도 실패하면 종료 코드 1
- 아직 장이 안 끝난 오늘 봉은 넣지 않는다
"""
import json
import math
import os
import sys
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

OUT = Path(__file__).resolve().parent.parent / "docs" / "diary" / "index_daily.json"
START = "2010-01-01"
# 키: (야후 기호, 시간대, 이 시각이 지나야 오늘 봉을 확정으로 봄)
INDEXES = {
    "kospi": ("^KS11", "Asia/Seoul", time(15, 45)),
    "kosdaq": ("^KQ11", "Asia/Seoul", time(15, 45)),
    "nasdaq": ("^IXIC", "America/New_York", time(16, 15)),
    "sp500": ("^GSPC", "America/New_York", time(16, 15)),
}

NAVER = {"kospi": "KOSPI", "kosdaq": "KOSDAQ"}
NAVER_DAYS = 30

# 야후에 빠졌거나 종가가 틀린 국장 봉 (네이버 일봉으로 대조, 2026-12-17). 시·고·저·종
FIX = {
    "kospi": {
        "2017-09-22": (2404.35, 2409.3, 2381.81, 2388.71),
        "2017-12-20": (2473.82, 2484.5, 2470.62, 2472.37),
        "2021-04-23": (3173.47, 3188.7, 3146.54, 3186.1),
        "2021-05-06": (3147.72, 3178.74, 3133.64, 3178.74),
        "2022-01-03": (2998.32, 3010.77, 2979.42, 2988.77),
        "2022-05-09": (2634.32, 2642.75, 2606.08, 2610.81),
    },
    "kosdaq": {
        "2017-09-22": (660.6, 662.39, 647.28, 648.95),
        "2017-12-20": (765.62, 766.4, 755.25, 755.27),
        "2022-01-03": (1038.97, 1039.67, 1030.57, 1037.83),
        "2022-05-09": (880.34, 880.78, 859.73, 860.84),
    },
}


def fetch(symbol):
    import yfinance as yf

    df = yf.Ticker(symbol).history(start=START, interval="1d", auto_adjust=False)
    return [(i.strftime("%Y-%m-%d"), r.Open, r.High, r.Low, r.Close) for i, r in df.iterrows()]


def fetch_naver(code):
    from .prices import naver_daily

    df = naver_daily(code, NAVER_DAYS, krx=False)
    return [] if df is None else [(i.strftime("%Y-%m-%d"), r.Open, r.High, r.Low, r.Close) for i, r in df.iterrows()]


def clean(rows, tz, closed_at, now=None):
    """빈 값·0·고저가 뒤집힌 봉과, 장이 안 끝난 오늘 봉을 뺀다."""
    now = (now or datetime.now(ZoneInfo("UTC"))).astimezone(ZoneInfo(tz))
    last = now.date() if now.time() >= closed_at else now.date() - timedelta(days=1)
    out = {}
    for d, *v in rows:
        if d > last.isoformat() or any(x is None or not math.isfinite(x) or x <= 0 for x in v):
            continue
        o, h, l, c = (round(float(x), 2) for x in v)
        if h < max(o, c) or l > min(o, c):
            continue
        out[d] = {"time": d, "open": o, "high": h, "low": l, "close": c}
    return out


def load(path):
    try:
        return {k: {r["time"]: r for r in v} for k, v in json.loads(path.read_text(encoding="utf-8")).items()}
    except FileNotFoundError:
        return {}


def save(data, path):
    """하루 한 줄로 저장 (바뀐 날만 변경 이력에 남음). 다 쓴 뒤 바꿔치기해서 중간에 끊겨도 기존 파일이 남는다."""
    parts = []
    for k in INDEXES:
        rows = [json.dumps(r, separators=(",", ":")) for _, r in sorted(data.get(k, {}).items())]
        parts.append(f'"{k}":[\n' + ",\n".join(rows) + "\n]")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text("{\n" + ",\n".join(parts) + "\n}\n", encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def run(path=OUT, fetcher=fetch, now=None, naver=fetch_naver):
    data, failed, got = load(path), [], False
    for k, (sym, tz, closed_at) in INDEXES.items():
        sources = [("야후", fetcher, sym)]
        if k in NAVER:
            sources.append(("네이버", naver, NAVER[k]))   # 뒤에 오는 값이 이긴다
        for name, get, code in sources:
            try:
                new = clean(get(code), tz, closed_at, now)
                if not new:
                    raise ValueError("받은 봉이 없음")
            except Exception as e:  # noqa: BLE001
                if k not in failed:
                    failed.append(k)
                print(f"{k} {name} 받기 실패 → 기존 값 유지: {type(e).__name__} {str(e)[:120]}")
                continue
            got = True
            data.setdefault(k, {}).update(new)
            print(f"{k} {name} 마지막 {max(new)}")
        if k in data:
            data[k].update(clean([(d, *v) for d, v in FIX.get(k, {}).items()], tz, closed_at, now))
            print(f"{k} {len(data[k])}일 · 마지막 {max(data[k])}")
    if got:
        save(data, path)
    return failed


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
