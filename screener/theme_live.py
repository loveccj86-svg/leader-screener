"""진행 중인 테마 종목 일봉 → docs/backtests/live/theme_live.json (연도별 주도주 차트 모아보기 '매일 갱신' 판이 읽음)

python -m screener.theme_live
- 대상: docs/backtests/live/themes.json (직접 정한 테마) + auto_themes.json (theme_detect.py 가 찾은 새 테마)
- 네이버 일봉(수정주가). 종가는 KRX 정규장 종가로 보정된 값 (prices.krx_close_fix)
- 고가·저가: 네이버 값에는 NXT 시간외 가격이 섞이는 날이 있어(한 해 20일 안팎) KRX 공식 고가·저가로 바꾼다.
  공식 값은 그날 밤에 올라오므로 16시 실행 때의 오늘 봉은 네이버 값이고, 밤 실행에서 바로잡힌다.
- 거래대금(a, 백만원): KRX 공식 실제 체결금액 (넥스트레이드 거래분은 들어 있지 않음). 공식 값이 아직 없는 날은
  (고가+저가+종가)/3 × 거래량 어림값을 넣고 그 날짜를 ae 에 적는다. 다음 실행에서 공식 값으로 바뀐다.
- KRX 하루치 csv 는 장중에 찍힌 값일 때가 있어(12/24 16:40 실행에서 확인) 거래량이 네이버보다 적으면 공식 값으로 쓰지 않는다 (finished).
  그런 날은 며칠 뒤 연도별 묶음이 올라오면 바뀐다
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
NXT_START = "2025-03-04"
KRX_DAY = "https://raw.githubusercontent.com/FinanceData/fdr_krx_data_cache/refs/heads/master/data/listing/krx/{}.csv"
KRX_YEAR = "https://raw.githubusercontent.com/Horororong/quant-marcap-runner/HEAD/data/krx_equities/yearly/marcap-{}.parquet"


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


def official(codes, new, today):
    """KRX 공식 일별 시세 {(코드, 날짜): (고, 저, 시, 거래대금 원, 거래량)} — 원주가. 며칠 늦게 올라오는 연도별 묶음이 확정 값이라 먼저 쓰고, 그 뒤 날짜는 하루치 csv.
    받지 못한 날은 빠질 뿐이고 실행은 계속된다."""
    import pandas as pd

    parts, years = [], []
    for y in range(today.year - (5 if new else 0), today.year + 1):   # 싣는 봉(약 4년) 전체의 거래대금이 필요
        try:
            x = pd.read_parquet(KRX_YEAR.format(y), columns=["Date", "Code", "Open", "High", "Low", "Amount", "Volume"])
            years.append(x[x["Code"].astype(str).isin(codes)])
        except Exception as e:  # noqa: BLE001
            print(f"  KRX {y}년 묶음 없음: {type(e).__name__}")
    for i in range(14 if new else 7):
        day = today - timedelta(days=i)
        if day.weekday() > 4:
            continue
        try:
            x = pd.read_csv(KRX_DAY.format(day.isoformat()), dtype={"Code": str})
            parts.append(x[x["Code"].isin(codes)].assign(Date=pd.Timestamp(day)))
        except Exception as e:  # noqa: BLE001
            print(f"  KRX {day} 하루치 없음: {type(e).__name__}")
    return {(str(r.Code), pd.Timestamp(r.Date).strftime("%Y-%m-%d")): (r.High, r.Low, r.Open, r.Amount, r.Volume)
            for x in parts + years for r in x.itertuples() if r.High > 0 and r.Open > 0}


def finished(code, s, krx):
    """이 종목의 공식 값 가운데 장이 끝난 뒤의 것만 {날짜: 값}. 장중에 찍힌 날은 None (예전에 잘못 받아 둔 값도 쓰지 않게)."""
    out = {}
    for i, t in enumerate(s["t"]):
        x = krx.get((code, t))
        if x:
            unit = x[2] / s["o"][i] if s["o"][i] else 1      # 수정주가 단위 (분할 전 거래량은 그만큼 늘려 비교)
            out[t] = x if x[4] * unit >= s["v"][i] * 0.999 else None
    return out


def fix_hl(s, old, krx):
    """고가·저가를 ① KRX 공식 값 ② 예전에 바로잡아 둔 값 순서로 바꾼다. 시가 비율로 수정주가 단위를 맞춘다
    (하루치 csv 의 종가는 받은 시각에 따라 시간외 가격일 때가 있어 쓰지 않는다)."""
    kept = {t: (old["h"][i], old["l"][i], old["o"][i]) for i, t in enumerate(old["t"])} if old else {}
    for i, t in enumerate(s["t"]):
        x = krx.get(t, kept.get(t)) if t >= NXT_START else None
        if not x:
            continue
        h, l, o = x[:3]
        k = s["o"][i] / o
        s["h"][i] = max(int(round(h * k)), s["o"][i], s["c"][i])
        s["l"][i] = min(int(round(l * k)), s["o"][i], s["c"][i])


def add_amount(s, old, krx):
    """거래대금(백만원)을 ① KRX 공식 값 ② 예전에 받아 둔 공식 값 ③ 어림값 순서로 넣는다. 어림값인 날짜는 ae 에 남긴다."""
    guess = set((old or {}).get("ae", []))
    kept = {t: a for t, a in zip(old["t"], old["a"]) if t not in guess} if old and "a" in old else {}
    s["a"], s["ae"] = [], []
    for i, t in enumerate(s["t"]):
        x = krx.get(t)
        if x and x[3] > 0:
            a = x[3] / 1e6
        elif t in kept and t not in krx:
            a = kept[t]
        else:
            a = (s["h"][i] + s["l"][i] + s["c"][i]) / 3 * s["v"][i] / 1e6
            s["ae"].append(t)
        s["a"].append(int(round(a)))


def fetch(code):
    from .prices import naver_daily

    return naver_daily(code, count=FETCH)


def fetch_shares(code):
    from .charts import _shares_one

    return _shares_one(code, False)


def run(live=LIVE, fetcher=fetch, sharer=fetch_shares, krxer=official, now=None):
    """반환: 실패한 종목 코드 목록"""
    themes = json.loads((live / "themes.json").read_text(encoding="utf-8"))["themes"]
    found = live / "auto_themes.json"
    if found.exists():
        themes = themes + [{**t, "auto": 1} for t in json.loads(found.read_text(encoding="utf-8"))["themes"]]
    path = live / "theme_live.json"
    try:
        prev = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        prev = {"stocks": {}}
    last, stocks, failed = last_closed_day(now), {}, []
    names = {c: n for t in themes for c, n in t["stocks"]}
    krx = krxer(set(names), {c for c in names if "a" not in prev["stocks"].get(c, {})}, datetime.fromisoformat(last).date())
    for code, name in names.items():
        old = prev["stocks"].get(code)
        try:
            s = pack(fetcher(code), last)
            if old and s["t"][-1] < old["t"][-1]:
                raise ValueError(f"받은 마지막 날 {s['t'][-1]} 이 기존 {old['t'][-1]} 보다 이전")
            done = finished(code, s, krx)
            fix_hl(s, old, done)
            add_amount(s, old, done)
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
