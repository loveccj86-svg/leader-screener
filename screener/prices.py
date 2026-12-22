"""시세 수집(yfinance)과 가격 기반 지표 계산"""
import time

import numpy as np
import pandas as pd


def _norm(d):
    d = d.copy()
    idx = pd.to_datetime(d.index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    d.index = idx.normalize()
    d = d.dropna(subset=["Close"])
    d = d[d["Close"] > 0]                       # 야후 국장에 섞이는 0 행 제거
    return d[~d.index.duplicated(keep="last")]


def download(symbols, period="3y", chunk=80, pause=2.0, adjust=True):
    """adjust=False → 분할만 반영하고 배당은 되돌리지 않은 가격 (역사적 신고가·주문 가격처럼 실제 호가와 맞아야 할 때)"""
    import yfinance as yf

    out = {}
    symbols = list(dict.fromkeys(symbols))
    for i in range(0, len(symbols), chunk):
        part = symbols[i : i + chunk]
        df = None
        for attempt in range(3):
            try:
                df = yf.download(
                    part, period=period, interval="1d", auto_adjust=adjust,
                    group_by="ticker", threads=True, progress=False,
                )
                break
            except Exception:  # noqa: BLE001
                time.sleep(5 * (attempt + 1))
        if df is None or df.empty:
            continue
        multi = isinstance(df.columns, pd.MultiIndex)
        lv0 = set(df.columns.get_level_values(0)) if multi else set()
        for s in part:
            try:
                d = df[s] if multi and s in lv0 else (df if not multi and len(part) == 1 else None)
            except KeyError:
                d = None
            if d is None or "Close" not in d:
                continue
            d = _norm(d)
            if len(d) >= 60:
                out[s] = d
        time.sleep(pause)

    # 묶음 요청에서 조용히 빠진 종목을 작은 묶음으로 한 번 더 받는다.
    # 야후는 80개를 한꺼번에 달라고 하면 일부를 빈 값으로 돌려줄 때가 있고,
    # 그러면 그 종목만 그날 점수 계산에서 통째로 빠진다.
    missing = [x for x in symbols if x not in out]
    if missing and chunk > 10:
        print(f"  1차 누락 {len(missing)}종목 재시도: {', '.join(missing[:8])}{' 외' if len(missing) > 8 else ''}")
        retry = download(missing, period=period, chunk=10, pause=1.0, adjust=adjust)
        out.update(retry)
        still = [x for x in missing if x not in out]
        if still:
            print(f"  재시도 후에도 없음 {len(still)}종목: {', '.join(still[:8])}{' 외' if len(still) > 8 else ''}")
    return out


# ── 국장 보정: 야후가 최근 봉을 빠뜨리면 네이버 일봉으로 교체 ─────────────────
_NAVER_IDX = {"^KS11": "KOSPI", "^KQ11": "KOSDAQ"}


NXT_START = pd.Timestamp("2025-03-04")   # NXT 개장. 이후 네이버 종가는 NXT 시간외(20시)까지 포함한 마지막 가격


def naver_prev_close(code, rows):
    """네이버 일별시세(모바일 API, 한 쪽 60줄) → {날짜: (종가, 기준가)}.
    종가 − 전일대비 = 그날의 기준가 = 전 거래일 KRX 정규장 종가 (규칙봇 rb_data.krx_close_fix 와 같은 방식).
    주의: 둘 다 '그날 거래된 원래 가격'이다. 증자·분할 전 날짜는 수정주가인 fchart 일봉과 단위가 다르다."""
    import requests

    out = {}
    for page in range(1, max(1, -(-rows // 60)) + 1):
        r = requests.get(f"https://m.stock.naver.com/api/stock/{code}/price",
                         params={"pageSize": 60, "page": page},
                         headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        r.raise_for_status()
        js = r.json()
        if not isinstance(js, list) or not js:
            break
        for it in js:
            try:
                c = float(str(it["closePrice"]).replace(",", ""))
                pre = float(str(it["compareToPreviousClosePrice"]).replace(",", ""))
            except (KeyError, TypeError, ValueError):
                continue
            if c > 0:
                out[pd.Timestamp(it["localTradedAt"]).normalize()] = (c, c - pre)
        if len(js) < 60:
            break
    return out


def naver_regular_close(code, day):
    """네이버 분봉에서 그날 15:30 까지의 마지막 종가 = KRX 정규장 종가. 없으면 None.
    (일봉의 마지막 봉은 다음 날 행이 없어 전일대비로 못 되돌리므로 분봉으로 메운다)"""
    import re
    import requests

    r = requests.get("https://fchart.stock.naver.com/sise.nhn",
                     params={"symbol": code, "timeframe": "minute", "count": 400, "requestType": 0},
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
    r.raise_for_status()
    key = pd.Timestamp(day).strftime("%Y%m%d")
    last = None
    for item in re.findall(r'data="([^"]+)"', r.text):
        f = item.split("|")
        if len(f) >= 5 and f[0].startswith(key) and f[0][8:12] <= "1530" and f[4] not in ("null", ""):
            last = float(f[4])
    return last if last and last > 0 else None


def adj_factors(close, raw):
    """날짜별 수정계수 = fchart 종가(수정주가) ÷ 일별시세 종가(원주가). 둘은 같은 순간의 가격이라 비율이 곧 계수다.
    계수는 증자·분할 날짜에만 바뀌므로, 이어진 같은 구간은 중앙값으로 묶어 원 단위 반올림 오차를 없앤다. 모르면 NaN."""
    c, r = np.asarray(close, float), np.asarray(raw, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        f = np.where((c > 0) & (r > 0), c / r, np.nan)
    out = np.full(len(f), np.nan)
    ok = np.flatnonzero(~np.isnan(f))
    i = 0
    while i < len(ok):
        j = i + 1
        while j < len(ok) and abs(f[ok[j]] / f[ok[i]] - 1) < 0.01:
            j += 1
        m = float(np.median(f[ok[i:j]]))
        out[ok[i:j]] = 1.0 if abs(m - 1) < 0.001 else m
        i = j
    return out


def krx_close_fix(d, code):
    """네이버 fchart 종가를 KRX 정규장 종가로 되돌린다 (NXT 개장 이후 봉만, 마지막 봉 = 오늘·장중은 그대로).
    fchart 는 시·고·저·종·거래량이 모두 수정주가 기준, 일별시세는 원주가 → 수정계수를 곱해 같은 기준으로 맞춘 뒤 넣는다.
    전날 종가에는 '다음 날' 계수를 쓴다: 권리락일 기준가는 이미 증자·분할 뒤 가격이기 때문.
    일별시세 조회가 실패하면 보정 없이 원본을 돌려준다 — 실행이 멈추지 않게."""
    if d is None or len(d) < 2 or not str(code).isdigit():
        return d
    idx = d.index
    need = int((idx >= NXT_START).sum())
    if need < 1:
        return d
    try:
        pc = naver_prev_close(code, need + 2)
    except Exception as e:  # noqa: BLE001
        print(f"  {code} 네이버 일별시세 실패 — 종가 보정 생략: {e}")
        return d
    d = d.copy()
    ic, ih, il = (d.columns.get_loc(k) for k in ("Close", "High", "Low"))
    rows = list(range(len(d) - 1))
    fixed = {}
    none = (np.nan, np.nan)
    fac = adj_factors(d["Close"].to_numpy(float), [pc.get(t, none)[0] for t in idx])
    for i in rows:
        k = pc.get(idx[i + 1], none)[1] * fac[i + 1]
        if k > 0:                                  # 계수를 모르는 날(NaN)은 원본 그대로
            fixed[i] = float(round(k))
    if idx[-1] >= NXT_START:                       # 마지막 봉(오늘 또는 어제): 분봉 15:30 종가로
        try:
            k = naver_regular_close(code, idx[-1])
            if k:
                fixed[len(d) - 1] = k
        except Exception as e:  # noqa: BLE001
            print(f"  {code} 네이버 분봉 실패 — 마지막 봉 보정 생략: {e}")
    for i, k in fixed.items():
        d.iat[i, ic] = k
        d.iat[i, ih] = max(d.iat[i, ih], k)
        d.iat[i, il] = min(d.iat[i, il], k)
    return d


def fill_halts(d):
    """거래정지일은 네이버가 시가·고가·저가를 0 으로 준다 → 종가로 채워 캔들이 0 까지 꽂히지 않게 (야후도 같은 방식)."""
    d = d.copy()
    for k in ("Open", "High", "Low"):
        d[k] = d[k].where(d[k] > 0, d["Close"])
    return d


def naver_daily(code, count=800, krx=True):
    """네이버 fchart 일봉 (증자·분할이 반영된 수정주가, 거래량 포함). code: 005930 / KOSPI / KOSDAQ
    krx=True 면 종목의 종가를 KRX 정규장 종가로 보정 (krx_close_fix). 지수는 그대로."""
    import re
    import requests

    r = requests.get(
        "https://fchart.stock.naver.com/sise.nhn",
        params={"symbol": code, "timeframe": "day", "count": count, "requestType": 0},
        headers={"User-Agent": "Mozilla/5.0"}, timeout=10,
    )
    r.raise_for_status()
    rows = []
    for item in re.findall(r'data="([^"]+)"', r.text):
        f = item.split("|")
        if len(f) < 6:
            continue
        try:
            rows.append((pd.Timestamp(f[0]), *(float(x) for x in f[1:6])))
        except ValueError:
            continue
    if not rows:
        return None
    d = pd.DataFrame(rows, columns=["Date", "Open", "High", "Low", "Close", "Volume"]).set_index("Date")
    d = fill_halts(_norm(d))
    return krx_close_fix(d, code) if krx else d


def _naver_code(sym):
    if sym in _NAVER_IDX:
        return _NAVER_IDX[sym]
    if sym.endswith((".KS", ".KQ")):
        return sym.split(".")[0]
    return None


def kr_freshen(px, symbols, workers=8, count=800):
    """국장 심볼 중 최근 거래일이 빠진 것만 네이버 일봉으로 교체. 바뀐 개수 반환
    count: 받을 봉 수 (부르는 쪽이 옛 봉을 이어 붙일 때는 짧게 — 종가 보정 조회가 봉 수만큼 늘어난다)"""
    from concurrent.futures import ThreadPoolExecutor

    try:
        ref = naver_daily("KOSPI", 10)
        latest = ref.index[-1] if ref is not None and len(ref) else None
    except Exception as e:  # noqa: BLE001
        print(f"  네이버 기준일 조회 실패: {e}")
        return 0
    if latest is None:
        return 0
    targets = [s for s in dict.fromkeys(symbols) if _naver_code(s)
               and (s not in px or px[s].index[-1] < latest)]
    print(f"  국장 기준일 {latest.date()} — 야후 누락/지연 {len(targets)}종목 네이버로 보정")

    def one(s):
        try:
            d = naver_daily(_naver_code(s), count if s in px else 800)
            return s, d if d is not None and len(d) >= 60 else None
        except Exception:  # noqa: BLE001
            return s, None

    n = 0
    with ThreadPoolExecutor(workers) as ex:
        for s, d in ex.map(one, targets):
            if d is not None:
                px[s] = d
                n += 1
    print(f"  네이버 보정 완료 {n}/{len(targets)}")
    return n


def auto_base_date(index_df, lookback=250):
    c = index_df["Close"].iloc[-lookback:]
    return c.idxmin()


def _ret(c, n):
    return c.iloc[-1] / c.iloc[-n - 1] - 1 if len(c) > n else np.nan


def price_metrics(d, base_date):
    c, v = d["Close"], d["Volume"].fillna(0)
    last = float(c.iloc[-1])
    r3, r6, r9, r12 = (_ret(c, n) for n in (63, 126, 189, 252))
    parts = [(0.4, r3), (0.2, r6), (0.2, r9), (0.2, r12)]
    avail = [(w, r) for w, r in parts if not np.isnan(r)]
    rs_raw = sum(w * r for w, r in avail) / sum(w for w, _ in avail) if avail else np.nan

    hi52 = float(c.iloc[-252:].max())
    since = c[c.index >= base_date]
    if len(since):
        mom = last / float(since.iloc[0]) - 1
        cyc_hi = float(since.max())
        cyc_dd = last / cyc_hi - 1
    else:
        mom = cyc_hi = cyc_dd = np.nan
    prev = c[c.index < base_date]
    pre1y = float(prev.iloc[-1] / prev.iloc[-253] - 1) if len(prev) > 253 else np.nan

    wk = c.resample("W-FRI").last().dropna()
    w10 = wk.rolling(10).mean().iloc[-1] if len(wk) >= 10 else np.nan
    w40 = wk.rolling(40).mean().iloc[-1] if len(wk) >= 40 else np.nan
    ma50 = c.rolling(50).mean().iloc[-1]
    ma200 = c.rolling(200).mean().iloc[-1] if len(c) >= 200 else np.nan

    chg = c.diff().iloc[-50:]
    vv = v.iloc[-50:]
    down_vol = vv[chg < 0].sum()
    ud = vv[chg > 0].sum() / down_vol if down_vol > 0 else np.nan
    avg50 = v.iloc[-51:-1].mean()
    vol_ratio = float(v.iloc[-1] / avg50) if avg50 > 0 else np.nan

    spark = wk.iloc[-52:]
    return {
        "price": last,
        "asof": c.index[-1].strftime("%Y-%m-%d"),
        "chg1d": _ret(c, 1),
        "r3m": r3, "r6m": r6, "r12m": r12,
        "rs_raw": rs_raw,
        "hi52": hi52,
        "from_hi52": last / hi52 - 1,
        "mom_base": mom,
        "cycle_high": cyc_hi,
        "cycle_dd": cyc_dd,
        "pre_base_1y": pre1y,
        "w10_gt_w40": bool(w10 > w40) if not (np.isnan(w10) or np.isnan(w40)) else None,
        "above_ma50": bool(last > ma50) if not np.isnan(ma50) else None,
        "above_ma200": bool(last > ma200) if not np.isnan(ma200) else None,
        "ud_ratio": ud,
        "vol_ratio": vol_ratio,
        "weekly": [round(float(x), 4) for x in spark.values],
        "weekly_dates": [x.strftime("%Y-%m-%d") for x in spark.index],
    }


def ftd_state(d, gain=0.0125, min_day=4, min_dd=-0.10):
    """오닐 팔로스루데이: 52주 고점 이후 최저 종가를 바닥 후보로 보고,
    반등 {min_day}일째 이후 +1.25% 이상 & 거래량 전일 대비 증가한 첫날을 팔로스루데이로 판정."""
    c, v = d["Close"].dropna(), d["Volume"].reindex(d["Close"].dropna().index).fillna(0)
    w = c.iloc[-252:]
    peak_i = int(np.argmax(w.values))
    after = w.iloc[peak_i:]
    low_i = int(np.argmin(after.values))
    low_date, low = after.index[low_i], float(after.iloc[low_i])
    peak_date, peak = w.index[peak_i], float(w.iloc[peak_i])
    dd = low / peak - 1
    pos = c.index.get_loc(low_date)
    days = len(c) - 1 - pos
    has_vol = v.iloc[-60:].sum() > 0
    ftd = None
    for k in range(pos + min_day, len(c)):
        chg = c.iloc[k] / c.iloc[k - 1] - 1
        if chg >= gain and (not has_vol or v.iloc[k] > v.iloc[k - 1]):
            ftd = {"date": c.index[k].strftime("%Y-%m-%d"), "day": k - pos, "chg": float(chg)}
            break
    if dd > min_dd:
        stage, text = "none", f"고점 대비 {dd:.0%} — 의미 있는 조정 아님"
    elif ftd:
        stage, text = "ftd", f"팔로스루데이 {ftd['date']} (반등 {ftd['day']}일째 +{ftd['chg']:.1%}) → 새 장세 시작 후보 {low_date:%Y-%m-%d}"
    elif days == 0:
        stage, text = "falling", f"바닥 미확인 — 오늘이 신저가 (고점 대비 {dd:.0%})"
    else:
        stage, text = "rally", f"바닥 후보 {low_date:%Y-%m-%d} · 반등 {days}일째 · 팔로스루데이 대기"
    return {"peak_date": peak_date.strftime("%Y-%m-%d"), "low_date": low_date.strftime("%Y-%m-%d"),
            "dd": float(dd), "from_low": float(c.iloc[-1] / low - 1), "rally_days": int(days),
            "ftd": ftd, "stage": stage, "text": text, "vol_used": bool(has_vol)}


def market_state(name, d):
    """CAN SLIM M + 신영 신호(2) 큰 상승/하락일 균형 + 분산일"""
    c, v = d["Close"], d["Volume"].fillna(0)
    last = float(c.iloc[-1])
    ma50 = float(c.rolling(50).mean().iloc[-1])
    ma200 = float(c.rolling(200).mean().iloc[-1]) if len(c) >= 200 else np.nan
    hi52 = float(c.iloc[-252:].max())
    r = c.pct_change()
    sigma = r.iloc[-378:-126].std() if len(r) > 378 else r.iloc[:-126].std()
    recent = r.iloc[-126:]
    big_up = int((recent > 3 * sigma).sum()) if sigma and not np.isnan(sigma) else None
    big_dn = int((recent < -3 * sigma).sum()) if sigma and not np.isnan(sigma) else None
    dist = 0
    if v.iloc[-25:].sum() > 0:
        for i in range(len(c) - 25, len(c)):
            if r.iloc[i] <= -0.002 and v.iloc[i] > v.iloc[i - 1]:
                dist += 1
    else:
        dist = None
    above50, above200 = last > ma50, (last > ma200 if not np.isnan(ma200) else None)
    if above50 and above200:
        status, label = "up", "상승 추세"
    elif not above50 and above200 is False:
        status, label = "down", "하락 추세"
    else:
        status, label = "pressure", "조정/압박"
    return {
        "name": name,
        "close": last,
        "asof": c.index[-1].strftime("%Y-%m-%d"),
        "chg1d": float(r.iloc[-1]),
        "ma50": ma50, "ma200": ma200,
        "from_hi52": last / hi52 - 1,
        "big_up_6m": big_up, "big_down_6m": big_dn,
        "dist_days_25": dist,
        "status": status, "label": label,
        "ftd": ftd_state(d),
    }
