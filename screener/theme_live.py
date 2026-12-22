"""진행 중인 테마 종목 일봉 → docs/backtests/live/theme_live.json (연도별 주도주 차트 모아보기 '매일 갱신' 판이 읽음)

python -m screener.theme_live
- 대상: docs/backtests/live/themes.json (테마가 바뀌면 이 파일만 고친다)
- 네이버 일봉(수정주가). 종가는 KRX 정규장 종가로 보정된 값 (prices.krx_close_fix)
- 장이 안 끝난 오늘 봉은 넣지 않는다 (15:45 KST 이후에만 오늘 봉을 확정으로 봄)
- 받기에 실패한 종목은 기존 값을 그대로 두고 종료 코드 1
"""
import json
import os
import sys
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

LIVE = Path(__file__).resolve().parent.parent / "docs" / "backtests" / "live"
BARS = 1000          # 화면에 싣는 봉 수 (3년 보기 + 240일선 준비 구간)
FETCH = 6000         # 역사적 최고가 계산용으로 상장 이후 전체를 받는다
CLOSED = time(15, 45)
KST = ZoneInfo("Asia/Seoul")


def last_closed_day(now=None):
    now = (now or datetime.now(KST)).astimezone(KST)
    return (now.date() if now.time() >= CLOSED else now.date() - timedelta(days=1)).isoformat()


def pack(d, last):
    """일봉 표 → 화면용 묶음. ath = 싣지 않은 앞 구간의 최고가 (없으면 0)"""
    d = d[d.index <= last]
    d = d[(d["Volume"] > 0) | (d["High"] > d["Low"])]      # 거래정지일 제외 (기존 모아보기와 같은 기준)
    if d.empty:
        raise ValueError("받은 봉이 없음")
    old, d = d.iloc[:-BARS], d.iloc[-BARS:]
    out = {"t": [i.strftime("%Y-%m-%d") for i in d.index], "ath": float(old["High"].max()) if len(old) else 0}
    for k, c in (("o", "Open"), ("h", "High"), ("l", "Low"), ("c", "Close"), ("v", "Volume")):
        out[k] = [int(round(float(x))) for x in d[c]]
    return out


def fetch(code):
    from .prices import naver_daily

    return naver_daily(code, count=FETCH)


def fetch_shares(code):
    from .charts import _shares_one

    return _shares_one(code, False)


def run(live=LIVE, fetcher=fetch, sharer=fetch_shares, now=None):
    """반환: 실패한 종목 코드 목록"""
    themes = json.loads((live / "themes.json").read_text(encoding="utf-8"))["themes"]
    path = live / "theme_live.json"
    try:
        prev = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        prev = {"stocks": {}}
    last, stocks, failed = last_closed_day(now), {}, []
    names = {c: n for t in themes for c, n in t["stocks"]}
    for code, name in names.items():
        old = prev["stocks"].get(code)
        try:
            s = pack(fetcher(code), last)
            if old and s["t"][-1] < old["t"][-1]:
                raise ValueError(f"받은 마지막 날 {s['t'][-1]} 이 기존 {old['t'][-1]} 보다 이전")
        except Exception as e:  # noqa: BLE001
            failed.append(code)
            print(f"{name} 받기 실패 → 기존 값 유지: {type(e).__name__} {str(e)[:120]}")
            if old:
                stocks[code] = old
            continue
        try:
            shares = sharer(code)
        except Exception as e:  # noqa: BLE001
            print(f"{name} 상장주식수 실패 → 기존 값: {type(e).__name__}")
            shares = None
        # 시총 ÷ 현재가로 구한 주식수라 매일 조금씩 흔들린다 → 0.5% 안쪽 차이는 예전 값을 쓴다
        prev_sh = (old or {}).get("shares")
        if prev_sh and (not shares or abs(shares / prev_sh - 1) < 0.005):
            shares = prev_sh
        stocks[code] = {"n": name, "shares": shares, **s}
        print(f"{name} {len(s['t'])}봉 · 마지막 {s['t'][-1]} 종가 {s['c'][-1]:,}")
    if not stocks:
        return failed
    body = {"asof": max(s["t"][-1] for s in stocks.values()), "themes": themes, "stocks": stocks}
    if {k: prev.get(k) for k in body} != body:              # 휴장일처럼 바뀐 게 없으면 파일을 건드리지 않는다
        body["updated"] = (now or datetime.now(KST)).astimezone(KST).strftime("%Y-%m-%d %H:%M")
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(body, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
        os.replace(tmp, path)
    return failed


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
