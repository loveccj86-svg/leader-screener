"""신규 상장 급등 → 반토막 감시 (사양: backtest-ema60 브랜치 backtest/HANDOFF_ipo_watch.md)

상장 직후 3거래일 이상 연속 급등(+30% 이상)한 국장 신규 상장주를 모아서, 고점 대비 -50 / -55 / -60% 선에
오는지 감시한다. **주문은 내지 않는다** — 감시·표시·결과 기록만.

판정은 백테스트(backtest/ipo_crash.py)와 똑같이, 그날까지의 데이터만 쓴다.
  연속 급등: 상장일 종가 > 시초가, 이후 매일 종가 > 전일 종가 → run 일
    상장일이 음봉·보합이면 둘째 날부터 센다 (2026-12-30 Jin: 제논 같은 종목도 넣기. 화면에 "첫날 음봉" 표시)
  급등폭: 연속 구간 최고가 / 상장일 시가 - 1
  고점: 상장일부터의 러닝 최고가. 저가가 처음 고점×0.5 이하가 된 날(-50% 첫 도달) 이후로 고정
  터치: 그 선 이하 저가 (-55·-60은 -50 첫 도달일부터 찾음). 진입가 = min(그날 시가, 선)
  감시 종료: 상장 후 250거래일, 또는 -60% 터치 후 60거래일

산출: docs/data/ipo_watch.json (화면) · data/ipo_list.csv (상장일 캐시, 손으로 보탤 수 있음)
      data/ipo_watch_log.json (터치한 선마다 이후 성과 — 백테스트와 실전 비교용)
실행: 정기 스크리닝(main.py) KR 끝에서 build() · 장중은 intraday.py가 refresh_live()
"""
import io
import math
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from .common import DATA, DOCS_DATA, read_json, write_json

KST = timezone(timedelta(hours=9))
OUT = DOCS_DATA / "ipo_watch.json"
LIST_FILE = DATA / "ipo_list.csv"
LOG_FILE = DATA / "ipo_watch_log.json"
NEW_RULE = "2023-06-26"          # 이날 이후 상장: 상장일 가격 범위 공모가 60~400% (신제도)
LV_NAMES = ("-50", "-55", "-60")
HZ = (1, 3, 5, 10, 20, 60)
DEFAULTS = {
    "run_min": 3, "surge_min": 0.3, "levels": [0.5, 0.45, 0.4], "near": 0.03, "approach": 0.10,
    "max_days": 250, "after_last": 60, "list_days": 380, "surge_state": -0.30,
    # 분할 재상장·이전상장 등 '신규 상장'이 아닌 것 (이름 또는 6자리 코드)
    "exclude": ["효성화학", "두산퓨얼셀", "솔루스첨단소재", "SK이터닉스", "이지바이오"],
}
BACKTEST_NOTE = ("백테스트(2015-06~2026-12, 상장폐지 포함): -55% 진입 뒤 20일 안 +10% 이상 반등 — 첫날 양봉 75%(48종목), "
                 "첫날 음봉 72%(18종목)")


def conf(cfg):
    c = dict(DEFAULTS)
    c.update((cfg or {}).get("ipo_watch", {}))
    return c


def _r(x, nd=4):
    if x is None:
        return None
    x = float(x)
    return None if math.isnan(x) or math.isinf(x) else round(x, nd)


# ---------------------------------------------------------------- 상장일 목록
def fetch_kind():
    """KRX KIND 상장법인 목록(상장일 포함). 코넥스 제외. 반환: DataFrame code,name,market,list_date"""
    import requests

    r = requests.get("https://kind.krx.co.kr/corpgeneral/corpList.do", params={"method": "download", "searchType": "13"},
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    t = pd.read_html(io.StringIO(r.content.decode("euc-kr", "replace")))[0]
    t = t[t["시장구분"].isin(["유가", "코스닥"])]
    return pd.DataFrame({
        "code": t["종목코드"].astype(str).str.zfill(6), "name": t["회사명"].astype(str),
        "market": t["시장구분"].map({"유가": "KOSPI", "코스닥": "KOSDAQ"}),
        "list_date": pd.to_datetime(t["상장일"]).dt.strftime("%Y-%m-%d"),
    })


def load_list(c, fetch=fetch_kind, today=None):
    """최근 상장 목록. KIND가 막히면 data/ipo_list.csv 캐시만 쓴다.
    캐시의 manual=1 행(손으로 보탠 종목)과 exclude=1 행(제외)은 KIND 갱신 때도 유지."""
    today = today or datetime.now(KST).strftime("%Y-%m-%d")
    cols = ["code", "name", "market", "list_date", "manual", "exclude"]
    old = pd.read_csv(LIST_FILE, dtype=str).fillna("") if LIST_FILE.exists() else pd.DataFrame(columns=cols)
    for k in cols:
        if k not in old:
            old[k] = ""
    src = "cache"
    try:
        new = fetch()
        since = (pd.Timestamp(today) - pd.Timedelta(days=int(c["list_days"]))).strftime("%Y-%m-%d")
        new = new[new.list_date >= since].copy()
        new["manual"], new["exclude"] = "", ""
        keep = old[(old.manual == "1") | (old.exclude == "1")]
        new = new[~new.code.isin(keep.code)]
        lst = pd.concat([keep[cols], new[cols]], ignore_index=True)
        # 목록에서 빠진 옛 행도 (결과 기록용) 기간 안이면 유지
        gone = old[~old.code.isin(lst.code) & (old.list_date >= since)]
        lst = pd.concat([lst, gone[cols]], ignore_index=True).sort_values("list_date")
        LIST_FILE.parent.mkdir(parents=True, exist_ok=True)
        lst.to_csv(LIST_FILE, index=False)
        src = "KIND"
    except Exception as e:  # noqa: BLE001
        print(f"  신규 상장 목록(KIND) 실패 → 캐시 사용: {e}")
        lst = old[cols]
    ex = set(c.get("exclude") or [])
    lst = lst[(lst.exclude != "1") & ~lst.name.str.contains("스팩") & ~lst.name.isin(ex) & ~lst.code.isin(ex)]
    return lst.reset_index(drop=True), src


def symbol(code, market):
    return f"{code}.{'KS' if market == 'KOSPI' else 'KQ'}"


# ---------------------------------------------------------------- 판정 (백테스트와 같은 규칙)
def analyze(t, o, h, l, c, cf):
    """상장일부터의 일봉 배열(거래정지일 제외)로 판정. 조건 미달이면 None.
    t: 'YYYY-MM-DD' 목록. 반환 dict는 화면 행 + 차트 표시 정보."""
    n = len(c)
    if n < 2:
        return None
    o, h, l, c = (np.asarray(a, float) for a in (o, h, l, c))
    s = 0 if c[0] > o[0] else 1          # 첫날이 양봉이 아니면 둘째 날부터
    e = 1
    while e < n and c[e] > c[e - 1]:
        e += 1
    run = e - s
    if run < int(cf["run_min"]):
        return None
    open0 = o[0]
    surge = h[s:e].max() / open0 - 1
    if surge < float(cf["surge_min"]):
        return None
    f50 = float(cf["levels"][0])
    pk, pki, hit = h[0], 0, None
    for i in range(1, min(n, int(cf["max_days"]))):
        if l[i] <= pk * f50:
            hit = i
            break
        if h[i] > pk:
            pk, pki = h[i], i
    lv = {nm: pk * f for nm, f in zip(LV_NAMES, cf["levels"])}
    touched = []
    if hit is not None:
        for nm, p in lv.items():
            j = next((k for k in range(hit, n) if l[k] <= p), None)
            if j is None:
                continue
            entry = min(o[j], p)
            touched.append({"lv": nm, "i": j, "date": t[j], "entry": _r(entry, 0), **outcome(h, l, j, entry)})
    last = n - 1
    t60 = next((x for x in touched if x["lv"] == "-60"), None)
    ended = n >= int(cf["max_days"]) or (t60 is not None and last - t60["i"] >= int(cf["after_last"]))
    done = {x["lv"] for x in touched}
    nxt = next((nm for nm in LV_NAMES if nm not in done), None)
    close = c[-1]
    dist = close / lv[nxt] - 1 if nxt else None
    today_hit = [x["lv"] for x in touched if x["i"] == last]
    if today_hit:
        state = f"터치 {today_hit[-1]}"
    elif dist is not None and dist <= float(cf["near"]):
        state = "근접"
    elif dist is not None and dist <= float(cf["approach"]):
        state = "접근"
    elif touched:
        state = "체결 후 추적"
    elif close / pk - 1 > float(cf["surge_state"]):
        state = "급등 중"
    else:
        state = "하락 중"
    return {
        "run": int(run), "bear0": bool(s), "surge": _r(surge), "open0": _r(open0, 0), "peak": _r(pk, 0), "peak_date": t[pki], "peak_i": pki,
        "levels": {k: _r(v, 0) for k, v in lv.items()}, "touched": touched, "state": state, "next_lv": nxt,
        "dist": _r(dist), "close": _r(close, 0), "dd": _r(close / pk - 1), "days": n, "ended": bool(ended),
    }


def outcome(h, l, j, entry):
    """진입일 j 기준 이후 성과 (백테스트와 같게 다음날부터의 최고가). 기간이 모자라면 None."""
    n = len(h)
    r = {}
    for k in HZ:
        r[f"r{k}"] = _r(h[j + 1:j + 1 + k].max() / entry - 1) if j + k < n else None
    e = min(n, j + 21)
    r["mae20"] = _r(min(l[j:e].min(), entry) / entry - 1)
    r["full20"] = j + 20 < n
    r["rmax"] = _r(h[j + 1:].max() / entry - 1) if j + 1 < n else None
    return r


def surge_cls(s):
    return "+100%↑" if s >= 1 else "+50~100%" if s >= 0.5 else "+30~50%"


# ---------------------------------------------------------------- 차트·행 만들기
def _ema(c, span):
    s = pd.Series(c, dtype=float).ewm(span=span, adjust=False).mean().to_numpy()
    return [None if i < span - 1 else round(float(v)) for i, v in enumerate(s)]


def chart_of(t, o, h, l, c, v, a):
    ch = {"t": list(t), "o": [round(x) for x in o], "h": [round(x) for x in h], "l": [round(x) for x in l],
          "c": [round(x) for x in c], "v": [int(x) for x in v], "e20": _ema(c, 20), "e60": _ema(c, 60)}
    ch["ip"] = {"peak": a["peak"], "lv": [a["levels"][k] for k in LV_NAMES]}
    ch["mk"] = {"ip": marks(t, a)}
    return ch


def marks(t, a):
    mk = [{"t": t[0], "p": "belowBar", "s": "arrowUp", "x": "상장", "c": "hi"},
          {"t": a["peak_date"], "p": "aboveBar", "s": "arrowDown", "x": "고점", "c": "s4"}]
    for x in a["touched"]:
        mk.append({"t": x["date"], "p": "belowBar", "s": "circle", "x": x["lv"], "c": "dd"})
    mk.sort(key=lambda m: m["t"])
    return mk


def row_of(sym, name, list_date, a):
    touched = [{k: v for k, v in x.items() if k != "i"} for x in a["touched"]]
    return {
        "symbol": sym, "sym": sym, "name": name, "list_date": list_date, "new_rule": list_date >= NEW_RULE,
        "run": a["run"], "bear0": a["bear0"], "surge": a["surge"], "cls": surge_cls(a["surge"]), "open0": a["open0"],
        "peak": a["peak"], "peak_date": a["peak_date"], "levels": a["levels"], "touched": touched,
        "state": a["state"], "next_lv": a["next_lv"], "dist": a["dist"], "close": a["close"], "dd": a["dd"],
        "days": a["days"],
    }


def _bars(d, list_date):
    d = d[(d.index >= pd.Timestamp(list_date)) & (d["Open"] > 0) & (d["Volume"] > 0)]
    return ([x.strftime("%Y-%m-%d") for x in d.index], d["Open"].to_numpy(float), d["High"].to_numpy(float),
            d["Low"].to_numpy(float), d["Close"].to_numpy(float), d["Volume"].to_numpy(float))


def update_log(log, sym, name, list_date, a, surge):
    """터치한 선마다 성과 기록 (감시가 끝난 뒤에도 남음). 키: 종목|선"""
    for x in a["touched"]:
        key = f"{sym}|{x['lv']}"
        rec = {k: v for k, v in x.items() if k != "i"}
        rec.update(sym=sym, name=name, list_date=list_date, new_rule=list_date >= NEW_RULE, surge=surge, bear0=a["bear0"])
        rec["complete"] = rec.get("r60") is not None
        log[key] = rec


def log_stats(log):
    out = {}
    for nm in LV_NAMES:
        rs = [x for x in log.values() if x["lv"] == nm]
        r20 = [x["r20"] for x in rs if x.get("r20") is not None]
        out[nm] = {"n": len(rs), "n20": len(r20),
                   "med20": _r(float(np.median(r20))) if r20 else None,
                   "hit10": _r(sum(v >= 0.10 for v in r20) / len(r20)) if r20 else None,
                   "mae20": _r(float(np.median([x["mae20"] for x in rs if x.get("mae20") is not None]))) if rs else None}
    return out


def build(cfg=None, daily=None, fetch=None, today=None, workers=8):
    """정기 실행: 목록 → 일봉 → 판정 → ipo_watch.json·결과 기록. daily(code, count) → DataFrame"""
    if daily is None:
        from .prices import naver_daily as daily
    c = conf(cfg)
    lst, src = load_list(c, fetch or fetch_kind, today)
    log = read_json(LOG_FILE, {})
    # 감시가 끝났어도 성과가 덜 채워진 기록은 계속 채운다
    need = {k.split("|")[0] for k, v in log.items() if not v.get("complete")}
    known = {symbol(r.code, r.market) for r in lst.itertuples()}
    extra = [s for s in need if s not in known]

    def one(item):
        sym, name, ld = item
        try:
            d = daily(sym.split(".")[0], count=400)
            return item, (None if d is None or not len(d) else d)
        except Exception as e:  # noqa: BLE001
            print(f"  일봉 실패 {sym}: {e}")
            return item, None

    items = [(symbol(r.code, r.market), r.name, r.list_date) for r in lst.itertuples()]
    items += [(s, log[next(k for k in log if k.startswith(s + "|"))]["name"],
               log[next(k for k in log if k.startswith(s + "|"))]["list_date"]) for s in extra]
    with ThreadPoolExecutor(workers) as ex:
        got = list(ex.map(one, items))
    rows, charts, fail = [], {}, 0
    for (sym, name, ld), d in got:
        if d is None:
            fail += 1
            continue
        t, o, h, l, cl, v = _bars(d, ld)
        a = analyze(t, o, h, l, cl, c)
        if a is None:
            continue
        update_log(log, sym, name, ld, a, a["surge"])
        if a["ended"]:
            continue
        rows.append(row_of(sym, name, ld, a))
        charts[sym] = chart_of(t, o, h, l, cl, v, a)
    rows.sort(key=sort_key)
    asof = max((ch["t"][-1] for ch in charts.values()), default=None)
    data = {"asof": asof, "generated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
            "source": src, "note": BACKTEST_NOTE, "cfg": {k: c[k] for k in ("run_min", "surge_min", "levels", "near", "approach", "max_days")},
            "rows": rows, "charts": charts, "stats": log_stats(log),
            "log": sorted(log.values(), key=lambda x: x["date"], reverse=True)[:40]}
    write_json(OUT, data)
    write_json(LOG_FILE, log, indent=1)
    return {"목록": len(lst), "출처": src, "감시": len(rows), "일봉실패": fail, "기록": len(log)}


def sort_key(r):
    return (0 if r["state"].startswith("터치") else 1, r["dist"] if r["dist"] is not None else 9.0)


# ---------------------------------------------------------------- 장중 갱신
def refresh_live(quotes, update_chart, cfg=None):
    """intraday.py에서 호출: 감시 종목 마지막 봉을 현재가로 바꾸고 상태·터치 다시 계산 (기록 파일은 안 건드림)"""
    if not OUT.exists():
        return {"updated": 0}
    import json

    data = json.loads(OUT.read_text(encoding="utf-8"))
    charts, rows = data.get("charts") or {}, data.get("rows") or []
    if not rows:
        return {"updated": 0}
    c = conf(cfg if cfg is not None else _cfg())
    qs = quotes([r["sym"] for r in rows])
    changed = 0
    for r in rows:
        ch, q = charts.get(r["sym"]), qs.get(r["sym"])
        if not ch or not q or not update_chart(ch, q, False):
            continue
        changed += 1
        a = analyze(ch["t"], ch["o"], ch["h"], ch["l"], ch["c"], c)
        if a is None:
            continue
        r.update(row_of(r["sym"], r["name"], r["list_date"], a))
        ch["ip"] = {"peak": a["peak"], "lv": [a["levels"][k] for k in LV_NAMES]}
        ch.setdefault("mk", {})["ip"] = marks(ch["t"], a)
    rows.sort(key=sort_key)
    today = max((q[0] for q in qs.values()), default=None)
    data["live"] = {"at": datetime.now(KST).strftime("%Y-%m-%d %H:%M"), "bar": today, "updated": changed}
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return data["live"]


def _cfg():
    from .common import load_config
    return load_config()
