"""장중 갱신 — 차트 모아보기(charts_{KR,US}.json)의 감시 종목만 현재가로 마지막 봉을 바꾸고
근접 거리·연속하락·오늘 이탈 타점을 다시 계산한다. 감시 목록 자체(어떤 종목이 들어가는지)는 장 마감 후 정기 스크리닝에서만 바뀐다.

국장: 네이버 일봉(장중 오늘 봉 포함) · 미장: yfinance 일봉(약 15분 지연)
실행: python -m screener.intraday KR   (또는 US)
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import numpy as np

from . import entry_watch
from .charts import EN_KEYS, EN_NAME
from .common import DOCS_DATA, read_json

KST = timezone(timedelta(hours=9))
SPAN = {"e5": 5, "e10": 10, "e20": 20, "e60": 60, "e240": 240}
SMA = {"s10": 10, "s20": 20}
KEYS = ("o", "h", "l", "c", "v", "e5", "e10", "e20", "e60", "e240", "kj", "s10", "s20")


def _rd(v, us):
    if v is None or not np.isfinite(v):
        return None
    return round(float(v), 2) if (us or abs(v) < 100) else round(float(v))


def quotes_kr(syms):
    from .prices import naver_daily

    def one(s):
        try:
            d = naver_daily(s.split(".")[0], count=5)
            if d is None or not len(d):
                return s, None
            r = d.iloc[-1]
            return s, (d.index[-1].strftime("%Y-%m-%d"), float(r.Open), float(r.High), float(r.Low), float(r.Close),
                       float(r.get("Volume", 0) or 0))
        except Exception:  # noqa: BLE001
            return s, None
    with ThreadPoolExecutor(8) as ex:
        return {s: q for s, q in ex.map(one, syms) if q}


def quotes_us(syms):
    from .prices import download
    px = download(syms, period="6mo", chunk=100, pause=1.0)   # download()가 60봉 미만은 버림
    out = {}
    for s, d in px.items():
        d = d.dropna(subset=["Close"])
        if len(d):
            r = d.iloc[-1]
            out[s] = (d.index[-1].strftime("%Y-%m-%d"), float(r.Open), float(r.High), float(r.Low), float(r.Close),
                      float(r.get("Volume", 0) or 0))
    return out


def update_chart(ch, q, us):
    """마지막 봉 교체 또는 새 봉 추가 + 선 마지막 값 갱신. 반환: 바뀌었으면 True"""
    day, o, h, l, c = q[:5]
    vol = int(q[5]) if len(q) > 5 and q[5] == q[5] else None
    t = ch["t"]
    if day < t[-1]:
        return False
    new = day > t[-1]
    if not new and [ch["o"][-1], ch["h"][-1], ch["l"][-1], ch["c"][-1]] == [_rd(o, us), _rd(h, us), _rd(l, us), _rd(c, us)] \
            and (vol is None or "v" not in ch or ch["v"][-1] == vol):
        return False
    if new:
        t.append(day)
        for k in KEYS:
            if k in ch:
                ch[k].append(None)
    ch["o"][-1], ch["h"][-1], ch["l"][-1], ch["c"][-1] = _rd(o, us), _rd(h, us), _rd(l, us), _rd(c, us)
    if "v" in ch:
        ch["v"][-1] = vol if vol is not None else (ch["v"][-1] or 0)
    for k, n in SPAN.items():
        if k in ch and len(ch[k]) >= 2 and ch[k][-2] is not None:
            a = 2 / (n + 1)
            ch[k][-1] = _rd(ch[k][-2] * (1 - a) + c * a, us)
    a = ch.get("ath")
    if a and a.get("p") is not None and h >= a["p"]:     # 장중에 역사적 신고가를 다시 갱신
        a.update(p=_rd(h, us), d=day, ago=0)
    for k, n in SMA.items():
        if k in ch and len(ch["c"]) >= n:
            w = [x for x in ch["c"][-n:] if x is not None]
            if len(w) == n:
                ch[k][-1] = _rd(sum(w) / n, us)
    if "kj" in ch and len(ch["h"]) >= 120:
        hh = [x for x in ch["h"][-120:] if x is not None]
        ll = [x for x in ch["l"][-120:] if x is not None]
        ch["kj"][-1] = _rd((max(hh) + min(ll)) / 2, us)
    if len(t) > 270:                       # 길이 유지
        for k in ("t",) + KEYS:
            if k in ch:
                del ch[k][0]
    return True


def add_mark(ch, sec, mk):
    lst = ch.setdefault("mk", {}).setdefault(sec, [])
    lst[:] = [m for m in lst if not (m["t"] == mk["t"] and m["x"] == mk["x"])]
    lst.append(mk)


def refresh_entry(mkt, secs, charts, qs):
    """엔벨로프·반토막: entry.json 의 거리·이탈을 현재가로 바꾸고 차트 모아보기 구역도 맞춘다"""
    n = entry_watch.refresh_live(mkt, qs)
    if not n:
        return
    b = read_json(entry_watch.OUT, {})[mkt]
    now = {r["sym"]: r for r in b["rows"]}
    old = {r["sym"] for r in secs.get("en", [])}
    secs["en"] = [{k: r.get(k) for k in EN_KEYS} for r in b["rows"]
                  if r["sym"] in charts and charts[r["sym"]].get("en") and r["sym"] in old and entry_watch.visible(r, b["conf"])]
    for r in secs["en"]:
        for k, x in now[r["sym"]]["ln"].items():
            if x["st"] == "broke" and x["hit"] > b["asof"]:
                add_mark(charts[r["sym"]], "en", {"t": x["hit"], "p": "belowBar", "s": "arrowUp", "x": EN_NAME[k], "c": k})
    print(f"  엔벨·반토막 {mkt}: {n}종목 현재가 반영")


def refresh(mkt):
    p = DOCS_DATA / f"charts_{mkt}.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    us = mkt == "US"
    charts, secs = data.get("charts") or {}, data.get("sections") or {}
    en_doc = (read_json(entry_watch.OUT, {}).get(mkt) or {}).get("rows") or []
    syms = list(dict.fromkeys([*charts, *(r["sym"] for r in en_doc)]))      # 엔벨·반토막은 아직 멀어 차트가 없는 종목도 현재가를 받음
    if not syms:
        return {"updated": 0}
    qs = quotes_us(syms) if us else quotes_kr(syms)
    changed = [s for s in charts if s in qs and update_chart(charts[s], qs[s], us)]
    today = max((q[0] for q in qs.values()), default=None)
    # 섹션 정보 다시 계산
    for r in secs.get("sw", []):
        ch = charts.get(r["sym"])
        if not ch:
            continue
        c = [x for x in ch["c"] if x is not None]
        run = 0
        for i in range(len(c) - 1, 0, -1):
            if c[i] < c[i - 1]:
                run += 1
            else:
                break
        r["streak"], r["chg"] = run, round(c[-1] / c[-2] - 1, 4) if len(c) > 1 else None
        if ch.get("e20") and ch["e20"][-1]:
            r["above_ma20"] = c[-1] >= ch["e20"][-1]
        if run >= 3:
            add_mark(ch, "sw", {"t": ch["t"][-1], "p": "aboveBar", "s": "arrowDown", "x": f"{run}일 하락", "c": "s4" if run >= 4 else "s3"})
    for r in secs.get("br", []):
        ch = charts.get(r["sym"])
        if not ch:
            continue
        r["hit"] = []
        for line, key, dk in (("EMA20", "e20", "dist20"), ("EMA60", "e60", "dist60")):
            if line not in (r.get("lines") or []) or key not in ch:
                continue
            prev = ch[key][-2] if len(ch[key]) > 1 else None
            if ch[key][-1]:
                r[dk] = round(ch["c"][-1] / ch[key][-1] - 1, 4)
            if prev and ch["l"][-1] is not None and ch["l"][-1] <= prev and ch["t"][-1] == today:
                r["hit"].append(line)
                add_mark(ch, "br", {"t": ch["t"][-1], "p": "belowBar", "s": "arrowUp", "x": f"{'E20' if key == 'e20' else 'E60'} 첫", "c": key})
    for r in secs.get("kj", []):
        ch = charts.get(r["sym"])
        if not ch or "kj" not in ch or not ch["kj"][-1]:
            continue
        r["dist"] = round(ch["c"][-1] / ch["kj"][-1] - 1, 4)
        prev = ch["kj"][-2] if len(ch["kj"]) > 1 else None
        if r.get("tag") == "첫 이탈 근접" and prev and ch["l"][-1] <= prev and ch["t"][-1] == today:
            r["hit"] = True
            add_mark(ch, "kj", {"t": ch["t"][-1], "p": "belowBar", "s": "arrowUp", "x": "기준 첫", "c": "kj"})
    for r in secs.get("dd", []):
        ch = charts.get(r["sym"])
        if not ch or not ch.get("dd"):
            continue
        pk = ch["dd"]["peak"]
        r["dd_now"] = round(ch["c"][-1] / pk - 1, 4)
        lv1 = ch["dd"]["lv"][0] if r.get("cls") != "테마" else ch["dd"]["lv"][1]
        if "근접" in (r.get("tag") or ""):
            r["left"] = round(lv1 / ch["c"][-1] - 1, 4)
            if ch["l"][-1] <= lv1 and ch["t"][-1] == today:
                r["hit"] = True
                add_mark(ch, "dd", {"t": ch["t"][-1], "p": "belowBar", "s": "circle", "x": "MDD -50%" if r.get("cls") != "테마" else "MDD -55%", "c": "dd"})
        if ch["l"][-1] <= ch["dd"]["stop"]:
            r["stop_hit"] = True
    try:
        refresh_entry(mkt, secs, charts, qs)
    except Exception as e:  # noqa: BLE001
        print(f"!!! 엔벨·반토막 장중 갱신 실패: {e}")
    data["live"] = {"at": datetime.now(KST).strftime("%Y-%m-%d %H:%M"), "bar": today, "updated": len(changed)}
    p.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return data["live"]


if __name__ == "__main__":
    for m in (sys.argv[1:] or ["KR"]):
        print(m, refresh(m.upper()))
        from . import step3_watch
        try:   # 240분봉이 새로 끝났을 때만 3단 판정을 다시 한다
            print("240분봉 3단 감시", step3_watch.refresh_live(m.upper()))
        except Exception as e:  # noqa: BLE001
            print(f"!!! 240분봉 3단 감시 장중 갱신 실패: {e}")
        from . import week_env
        try:   # 주봉 엔벨: 선 근처 종목의 거리를 현재가로 다시 계산
            print("주봉 엔벨 감시", week_env.refresh_live(quotes_us if m.upper() == "US" else quotes_kr, m.upper()))
        except Exception as e:  # noqa: BLE001
            print(f"!!! 주봉 엔벨 감시 장중 갱신 실패: {e}")
        if m.upper() == "KR":
            from . import ipo_watch
            try:   # 신규 상장 반토막 감시도 현재가로 상태·터치 다시 계산
                print("신규 상장 감시", ipo_watch.refresh_live(quotes_kr, update_chart))
            except Exception as e:  # noqa: BLE001
                print(f"!!! 신규 상장 감시 장중 갱신 실패: {e}")
