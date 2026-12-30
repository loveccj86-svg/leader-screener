"""240분봉 3단 통과 감시 (국장/미장) — 당근밭배추장수 밴드매매 3단 체크

규칙 (Jin 2026-12-30)
  1단 일봉 저가가 볼린저밴드(20일, 2σ) 하단 또는 엔벨로프(20일 -10%) 하단에 닿음. 선은 전날까지의 종가로 만든 값
  2단 240분봉 RSI(14) 30 미만
  3단 그 상태에서 240분봉 MFI(14) 가 10 미만으로 새로 내려감 → 통과
  금지: MFI 가 10 밑으로 내려갔는데 그때 RSI 가 아직 30 이상
  늦음: MFI 가 먼저 급락하고 RSI 가 나중에 30 밑으로 옴 (순서가 반대, 통과로 치지 않음)
  1단은 최근 touch_days(5) 거래일 안에 닿은 것만 유효. MFI 급락 한 번 = 10 밑으로 내려간 뒤 20 을 회복할 때까지
  판정은 백테스트 backtest-ema60 브랜치의 재점검판(24시간 240분봉)과 같다
240분봉
  미장: 24시간. 한국 시간 02·06·10·14·18·22시 시작(하루 6개). 자료가 없는 밤 시간은 직전 종가·거래량 0
  국장: 09:00~13:00, 13:00~15:30 (하루 2개). 야후 분봉에 빠지는 장 끝 동시호가는 일봉 종가로 맞춘다
  끝난 봉만 쓴다 (만들어지는 중인 봉은 값이 바뀌므로)
출력: docs/data/step3.json — 주문 기능 없음
실행: python -m screener.step3_watch KR US   (이 감시만 따로)
"""
import sys
import time
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from .common import DATA, DOCS_DATA, load_config, read_json, write_json

OUT = DOCS_DATA / "step3.json"
CANDS = DATA / "step3_cands.json"      # 장중에 다시 판정할 후보와 최근 일봉 선 (화면에는 안 씀)
TZ = {"KR": "Asia/Seoul", "US": "America/New_York"}
SESSION = {"KR": (540, 930), "US": (570, 960)}   # 정규장 (분)
DEFAULTS = {
    "rsi": 30, "mfi": 10, "mfi_reset": 20,
    "touch_days": 5,         # 1단이 유효한 거래일
    "pass_days": 5,          # 통과를 화면에 두는 거래일
    "near": 0.05,            # 하단 선 위 5% 안이면 60분봉도 받아 둔다 (장중에 새로 닿을 수 있어)
    "lag_kr": 25, "lag_us": 35,   # 봉이 끝난 뒤 자료가 들어올 때까지 기다리는 분
}
OHLCV = ["Open", "High", "Low", "Close", "Volume"]


def conf(cfg):
    c = dict(DEFAULTS)
    c.update({k: v for k, v in (cfg.get("step3_watch") or {}).items() if not k.startswith("_")})
    return c


def rsi(c, n=14):
    """와일더 방식 (트레이딩뷰·증권사 앱과 같음)"""
    c = np.asarray(c, float)
    r = np.full(len(c), np.nan)
    if len(c) <= n:
        return r
    x = np.diff(c)
    u, d = np.maximum(x, 0), np.maximum(-x, 0)
    a, b = u[:n].mean(), d[:n].mean()
    r[n] = 100 - 100 / (1 + a / b) if b > 0 else 100
    for i in range(n, len(x)):
        a, b = (a * (n - 1) + u[i]) / n, (b * (n - 1) + d[i]) / n
        r[i + 1] = 100 - 100 / (1 + a / b) if b > 0 else 100
    return r


def mfi(h, l, c, v, n=14):
    tp = (np.asarray(h, float) + l + c) / 3
    up = np.r_[False, tp[1:] > tp[:-1]]
    dn = np.r_[False, tp[1:] < tp[:-1]]
    f = tp * v
    p = pd.Series(np.where(up, f, 0.0)).rolling(n).sum().to_numpy()
    q = pd.Series(np.where(dn, f, 0.0)).rolling(n).sum().to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(p + q > 0, 100 * p / (p + q), np.nan)
    r[:n] = np.nan
    return r


def daily_lines(d):
    """일봉 → (볼밴 하단, 엔벨 -10% 하단). i 번째 값 = i 일 종가까지로 만든, 다음 거래일에 쓰는 선"""
    c = d["Close"]
    m, s = c.rolling(20).mean(), c.rolling(20).std(ddof=0)
    return (m - 2 * s).to_numpy(float), (m * 0.9).to_numpy(float)


def day_info(d, keep=45):
    """최근 일봉을 [날짜, 그날 쓴 선(볼밴·엔벨 하단 중 먼저 닿는 쪽), 저가, 종가, 엔벨 하단] 으로. next = 다음 거래일에 쓸 선"""
    bl, el = daily_lines(d)
    line = np.fmax(bl, el)
    n = len(d)
    a = max(20, n - keep)
    lo, c = d["Low"].to_numpy(float), d["Close"].to_numpy(float)
    days = [[d.index[i].strftime("%Y-%m-%d"), float(line[i - 1]), float(lo[i]), float(c[i]), float(el[i - 1])] for i in range(a, n)]
    return {"days": days, "next": float(line[-1]), "next_el": float(el[-1])}


def us_next_day(day):
    """다음 미국 거래일 (주말·정기 휴장일 건너뜀)"""
    from pandas.tseries import holiday as H

    global _US_CAL
    if _US_CAL is None:
        class NYSE(H.AbstractHolidayCalendar):
            rules = [H.Holiday("신정", month=1, day=1, observance=H.sunday_to_monday), H.USMartinLutherKingJr, H.USPresidentsDay, H.GoodFriday,
                     H.USMemorialDay, H.Holiday("준틴스", month=6, day=19, observance=H.nearest_workday),
                     H.Holiday("독립기념일", month=7, day=4, observance=H.nearest_workday), H.USLaborDay, H.USThanksgivingDay,
                     H.Holiday("성탄절", month=12, day=25, observance=H.nearest_workday)]
        _US_CAL = NYSE()
    off = set(_US_CAL.holidays(day, day + pd.Timedelta(days=12)))
    d = day + pd.Timedelta(days=1)
    while d.weekday() >= 5 or d in off:
        d += pd.Timedelta(days=1)
    return d


_US_CAL = None


def bars240(mkt, x):
    """60분봉(현지 시간 index) → 240분봉. index = 봉이 끝나는 한국 시간
    미장은 다음 거래일 새벽 봉까지 미리 만들어 둔다 (부르는 쪽에서 아직 안 끝난 봉을 잘라 낸다)"""
    if mkt == "KR":
        b = x.index.normalize() + pd.to_timedelta(np.where(x.index.hour < 13, 13 * 60, 15 * 60 + 30), unit="m")
    else:
        k = _to_kst(x.index)
        b = (k - pd.Timedelta(hours=2)).floor("4h") + pd.Timedelta(hours=6)
    g = x.groupby(b).agg(Open=("Open", "first"), High=("High", "max"), Low=("Low", "min"), Close=("Close", "last"), Volume=("Volume", "sum"))
    if mkt == "US":   # 거래일 D = 전날 20:00 ~ D 20:00 (뉴욕). 그 안의 빈 봉을 직전 종가로 채운다
        day = (x.index + pd.Timedelta(hours=4)).normalize().unique()
        day = day.append(pd.DatetimeIndex([us_next_day(day[-1])]))
        first = _to_kst(day - pd.Timedelta(hours=4))
        first = (first - pd.Timedelta(hours=2)).ceil("4h") + pd.Timedelta(hours=6)
        full = np.unique(np.concatenate([(first + pd.Timedelta(hours=4 * q)).values for q in range(6)]))
        g = g.reindex(pd.DatetimeIndex(np.union1d(full, g.index.values)))
        g["Close"] = g["Close"].ffill()
        for q in ("Open", "High", "Low"):
            g[q] = g[q].fillna(g["Close"])
        g["Volume"] = g["Volume"].fillna(0)
        g = g.dropna()
    return g


def _to_kst(ix):
    return ix.tz_localize("America/New_York", ambiguous=True, nonexistent="shift_forward").tz_convert("Asia/Seoul").tz_localize(None)


def fit_close(x, days):
    """국장: 날마다 마지막 60분봉 종가를 일봉 종가(동시호가 포함)로 맞춘다"""
    cl = {r[0]: r[3] for r in days}
    last = pd.Series(np.arange(len(x)), index=x.index).groupby(x.index.normalize()).max()
    x = x.copy()
    ic, ih, il = (x.columns.get_loc(k) for k in ("Close", "High", "Low"))
    for day, i in last.items():
        c = cl.get(day.strftime("%Y-%m-%d"))
        if c and x.index[i].hour >= 14:
            x.iat[i, ic] = c
            x.iat[i, ih] = max(x.iat[i, ih], c)
            x.iat[i, il] = min(x.iat[i, il], c)
    return x


def evaluate(mkt, x, info, now, c):
    """한 종목 판정. x = 60분봉(현지 시간, 미장은 시간외 포함), info = day_info, now = 한국 시간(naive)
    반환 None(해당 없음) 또는 {"stage": pass|ban|late|wait_mfi|wait_rsi, ...}"""
    x = x.dropna(subset=["Close"])
    x = x[x["Close"] > 0]
    x = x[~x.index.duplicated(keep="last")].sort_index()
    if mkt == "KR":
        x = fit_close(x, info["days"])
    m = x.index.hour * 60 + x.index.minute
    reg = x[(m >= SESSION[mkt][0]) & (m < SESSION[mkt][1])]
    if len(reg) < 60:
        return None
    # 1단: 정규장 60분봉마다 그날 선에 닿았는지
    rd = reg.index.normalize()
    udays = rd.unique()
    di = udays.get_indexer(rd)
    known = {r[0]: r for r in info["days"]}
    lastday = info["days"][-1][0]
    names = [u.strftime("%Y-%m-%d") for u in udays]
    line = np.array([known[s][1] if s in known else (info["next"] if s > lastday else np.nan) for s in names])
    el = np.array([known[s][4] if s in known else (info["next_el"] if s > lastday else np.nan) for s in names])
    low = reg["Low"].to_numpy(float)
    hit = low <= line[di]
    for k, s in enumerate(names):                # 60분봉에 안 잡힌 저가(동시호가)는 그날 마지막 봉에 표시
        if s in known and known[s][2] <= line[k] and not hit[di == k].any():
            hit[np.flatnonzero(di == k)[-1]] = True
    last = np.maximum.accumulate(np.where(hit, di, -99))
    dlow = pd.Series(low).groupby(di).min().to_numpy()
    deep = np.array([min(dlow[k], known[s][2]) if s in known else dlow[k] for k, s in enumerate(names)]) <= el   # 엔벨 -10% 까지 온 날
    # 240분봉 (끝난 것만)
    g = bars240(mkt, x)
    g = g[g.index <= pd.Timestamp(now) - pd.Timedelta(minutes=c["lag_kr"] if mkt == "KR" else c["lag_us"])]
    if len(g) < 60:
        return None
    r = rsi(g["Close"].to_numpy(float))
    mf = mfi(g["High"].to_numpy(float), g["Low"].to_numpy(float), g["Close"].to_numpy(float), g["Volume"].to_numpy(float))
    rk = reg.index if mkt == "KR" else _to_kst(reg.index)
    i0 = np.searchsorted(rk.values, (g.index - pd.Timedelta(minutes=30)).values)   # 봉이 끝난 뒤 첫 정규장 60분봉
    nd = len(names)
    shut = udays[-1] + pd.Timedelta(minutes=SESSION[mkt][1])
    shut = shut if mkt == "KR" else _to_kst(pd.DatetimeIndex([shut]))[0]
    dayof = np.array([di[i] if i < len(di) else (nd - 1 if e < shut else nd) for i, e in zip(i0, g.index)])   # 그 봉 다음에 살 수 있는 거래일
    ev, run, done, first = [], False, False, -1
    for j in range(15, len(g)):
        if not run and mf[j] < c["mfi"] and mf[j - 1] >= c["mfi"]:
            run, done, first = True, False, j
        elif run and mf[j] >= c["mfi_reset"]:
            run = False
        if i0[j] < 1 or not run or not mf[j] < c["mfi"]:
            continue
        d0 = dayof[j]
        if d0 - last[i0[j] - 1] > c["touch_days"]:
            continue
        ok = r[j] < c["rsi"]
        if j == first:
            ev.append(("pass" if ok else "ban", j, d0))
            done = ok
        elif not done and ok:
            ev.append(("late", j, d0))
            done = True
    j = len(g) - 1
    dnow = dayof[j]
    ago_t = int(dnow - last[-1])
    recent = [e for e in ev if dnow - e[2] <= c["pass_days"]]
    good = [e for e in recent if e[0] == "pass"]
    tail = ev[-1] if ev and run and ev[-1][1] >= first else None
    if tail and tail[0] == "ban":
        stage, e = "ban", tail
    elif good:
        stage, e = "pass", good[-1]
    elif recent and recent[-1][0] == "late":
        stage, e = "late", recent[-1]
    elif ago_t <= c["touch_days"]:
        stage, e = ("wait_mfi" if r[j] < c["rsi"] else "wait_rsi"), None
    else:
        return None
    out = {"stage": stage, "rsi": float(r[j]), "mfi": float(mf[j]), "close": float(reg["Close"].iloc[-1])}
    if last[-1] >= 0:
        k = int(last[-1])
        ref = e[2] if e else dnow                # 통과·금지는 그 신호가 나온 때 기준
        out["touch"] = {"d": names[k], "ago": max(0, nd - 1 - k), "lv": float(line[k]),
                        "env": bool(deep[max(0, int(ref) - c["touch_days"]):int(ref) + 1].any())}
    if e:
        q = e[1]
        out["ev"] = {"t": g.index[q].strftime("%Y-%m-%d %H:%M"), "rsi": float(r[q]), "mfi": float(mf[q]), "px": float(g["Close"].iloc[q])}
    out["bar"] = g.index[j].strftime("%Y-%m-%d %H:%M")
    return out


def fetch60(mkt, syms, chunk=40, pause=2.0, again=True):
    """60분봉 6개월 (현지 시간). 미장은 프리·애프터마켓 포함"""
    import yfinance as yf

    out = {}
    for i in range(0, len(syms), chunk):
        part = syms[i:i + chunk]
        try:
            df = yf.download(part, period="6mo", interval="60m", auto_adjust=False, prepost=mkt == "US",
                             group_by="ticker", threads=8, progress=False)
        except Exception as e:  # noqa: BLE001
            print(f"  60분봉 묶음 실패: {e}")
            df = None
        for s in part:
            try:
                d = df[s][OHLCV].dropna(subset=["Close"])
            except (KeyError, TypeError):
                continue
            if len(d):
                d = d.copy()
                d.index = d.index.tz_convert(TZ[mkt]).tz_localize(None)
                out[s] = d.astype(float)
        time.sleep(pause)
    miss = [s for s in syms if s not in out]
    if miss and again:
        time.sleep(10)
        out.update(fetch60(mkt, miss, 10, 3.0, again=False))
    return out


def now_kst():
    return datetime.now(timezone(timedelta(hours=9))).replace(tzinfo=None)


def last_end(mkt, now, c):
    """지금 볼 수 있는 가장 최근 240분봉이 끝난 시각 (새 봉이 있을 때만 다시 받기 위해)"""
    t = pd.Timestamp(now) - pd.Timedelta(minutes=c["lag_kr"] if mkt == "KR" else c["lag_us"])
    if mkt == "US":
        return ((t - pd.Timedelta(hours=2)).floor("4h") + pd.Timedelta(hours=2)).strftime("%Y-%m-%d %H:%M")
    m, day = t.hour * 60 + t.minute, t.normalize()
    return (day + pd.Timedelta(minutes=930 if m >= 930 else 780 if m >= 780 else -510)).strftime("%Y-%m-%d %H:%M")


def assemble(mkt, cands, c, now, head):
    px = fetch60(mkt, [r["sym"] for r in cands]) if cands else {}
    if cands and len(px) < len(cands) * 0.5:
        raise RuntimeError(f"60분봉을 {len(px)}/{len(cands)}종목만 받음 — 기존 목록 유지")
    rows = []
    for r in cands:
        if r["sym"] not in px:
            continue
        e = evaluate(mkt, px[r["sym"]], r["info"], now, c)
        if e:
            rows.append({k: r[k] for k in ("sym", "code", "name", "src", "cap")} | {"line": r["info"]["next"]} | e)
    rows.sort(key=lambda r: -(r["cap"] or 0))
    return {**head, "generated": now.strftime("%Y-%m-%d %H:%M"), "end": last_end(mkt, now, c),
            "bar": max((r["bar"] for r in rows), default=None), "missing": sorted({r["sym"] for r in cands} - set(px)),
            "conf": c, "rows": rows, "fetched": len(px)}


def summary(b):
    n = {k: sum(r["stage"] == k for r in b["rows"]) for k in ("pass", "wait_mfi", "wait_rsi", "ban", "late")}
    return {"universe": b["universe"], "60분봉": b["fetched"], "누락": len(b["missing"]), **n}


def run(mkt, cfg, unis, download, freshen=None):
    from . import watch
    c = conf(cfg)
    fcache = read_json(DATA / "fundamentals.json", {})
    shares = read_json(watch.SHARES_FILE, {})
    names, src = {}, {}
    for idx, (df, _) in unis.items():
        for r in df.itertuples():
            names.setdefault(r.symbol, r.name if isinstance(r.name, str) and r.name != "nan" else None)
            src[r.symbol] = f"{src[r.symbol]}·{idx}" if r.symbol in src else idx
    for s, (nm, _) in watch.leaders_for(mkt).items():
        names[s] = names.get(s) or nm
        src.setdefault(s, "과거주도주")
    syms = sorted(names)
    base = "^KS11" if mkt == "KR" else "^GSPC"
    px = download([base] + syms, period="6mo", adjust=False)
    if mkt == "KR" and freshen:
        freshen(px, [base] + syms, count=120)
    ix = px.pop(base, None)
    asof = max((d.index[-1] for d in px.values()), default=None)
    if asof is None:
        return None
    uni, cands = 0, []
    for s in syms:
        d = px.get(s)
        if d is None or len(d) < 30 or (asof - d.index[-1]).days > 5 or float(d["Volume"].iloc[-5:].fillna(0).sum()) == 0:
            continue
        uni += 1
        info = day_info(d)
        near = info["days"][-1][3] / info["next"] - 1 <= c["near"]
        # 통과를 pass_days 동안 보여 주므로, 그 통과의 근거가 된 1단까지 거슬러 본다
        if near or any(r[2] <= r[1] for r in info["days"][-(c["touch_days"] + c["pass_days"] + 1):]):
            cap = (fcache.get(s) or {}).get("mktcap") or (float(shares[s]) * info["days"][-1][3] if shares.get(s) else None)
            info["days"] = [[r[0], *(float(f"{v:.7g}") for v in r[1:])] for r in info["days"][-40 if mkt == "KR" else -12:]]
            cands.append({"sym": s, "code": s.split(".")[0] if mkt == "KR" else s, "name": names.get(s) or (fcache.get(s) or {}).get("name") or s,
                          "src": src.get(s, ""), "cap": cap, "info": info})
    ic = ix["Close"].to_numpy(float) if ix is not None else []
    head = {"asof": asof.strftime("%Y-%m-%d"), "universe": uni, "idx20": float(ic[-1] / ic[-21] - 1) if len(ic) > 21 else None}
    doc = read_json(OUT, {})
    doc[mkt] = assemble(mkt, cands, c, now_kst(), head)
    write_json(OUT, doc)
    saved = read_json(CANDS, {})
    saved[mkt] = cands
    write_json(CANDS, saved)
    return summary(doc[mkt])


def refresh_live(mkt):
    """장중: 240분봉이 새로 끝났을 때만 후보 종목의 60분봉을 다시 받아 판정한다"""
    doc = read_json(OUT, {})
    b, cands = doc.get(mkt), read_json(CANDS, {}).get(mkt)
    if not b or not cands:
        return "자료 없음"
    now = now_kst()
    if last_end(mkt, now, b["conf"]) <= b["end"]:
        return "새로 끝난 봉 없음"
    head = {k: b[k] for k in ("asof", "universe", "idx20")}
    doc[mkt] = assemble(mkt, cands, b["conf"], now, head)
    write_json(OUT, doc)
    return summary(doc[mkt])


if __name__ == "__main__":
    from . import prices, universe
    cf = load_config()
    for m in (sys.argv[1:] or ["KR", "US"]):
        u = {n: universe.get_constituents(n) for n in cf["markets"][m]["indexes"]}
        print(m, run(m, cf, u, prices.download, prices.kr_freshen))
