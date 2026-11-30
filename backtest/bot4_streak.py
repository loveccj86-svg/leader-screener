"""봇4 — 기준봉 이후 3·4일 연속하락 종가매수 백테스트 (2026-10-02 이후 신호).

기준봉(D0): KOSPI 시총 상위100 제외, 거래대금(전형가x거래량) >= 500억,
           고가/전일종가 >= +15%, 고가/당일저가 >= +15%, 종가/시가 >= +10%
연속하락: 종가 < 전일종가. 기준봉 다음날부터 WINDOW 거래일 안에서 처음 나온 연속하락 구간 1개만 사용.
매매 (모두 종가 매수, 매회 동일 금액, 익절은 평단 +TP 지정가 전량):
  A. 3일째 종가가 MA20 위:  3일째 종가 1차 → 4일째 하락이면 4일째 종가 2차, 아니면 4일째 종가 청산
                            → 2차 후 5일째 하락 아니면 5일째 종가 청산, 하락이면 6일째 종가 청산
  B. 3일째 종가가 MA20 아래: 4일째 하락이면 4일째 종가 1차만, 5일째 하락 아니면 5일째 종가 청산,
                            하락이면 6일째 종가 청산
  매수 다음날부터 고가 >= 평단 x (1+TP) 이면 그 가격에 익절(갭상승도 지정가 체결)
"""
import io
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import yfinance as yf

ROOT = Path(__file__).parent
OUT = ROOT / "results_bot4"
OUT.mkdir(exist_ok=True)
CACHE = OUT / "ohlcv.csv.gz"
SIG_FROM = "2026-10-02"
WINDOW = 15
COST = 0.0023           # 왕복 수수료+세금
TPS = [0.03, 0.04, 0.05, 0.06, 0.08, 0.10]
BASE_TP = 0.06
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36"}


# ---------------------------------------------------------------- universe
def universe():
    errs = []
    try:  # KIND 상장법인 목록
        rows = []
        for mkt, suf in [("stockMkt", ".KS"), ("kosdaqMkt", ".KQ")]:
            r = requests.get("https://kind.krx.co.kr/corpgeneral/corpList.do",
                             params={"method": "download", "marketType": mkt}, headers=UA, timeout=30)
            t = pd.read_html(io.StringIO(r.content.decode("euc-kr", "ignore")))[0]
            for _, x in t.iterrows():
                rows.append((f"{int(x['종목코드']):06d}", str(x["회사명"]), suf))
        if len(rows) > 2000:
            return pd.DataFrame(rows, columns=["code", "name", "suf"]), "KIND"
        errs.append(f"KIND {len(rows)}")
    except Exception as e:  # noqa: BLE001
        errs.append(f"KIND {e}")
    try:
        import FinanceDataReader as fdr
        rows = []
        for mkt, suf in [("KOSPI", ".KS"), ("KOSDAQ", ".KQ")]:
            t = fdr.StockListing(mkt)
            col = "Code" if "Code" in t.columns else "Symbol"
            rows += [(c, n, suf) for c, n in zip(t[col], t["Name"])]
        if len(rows) > 2000:
            return pd.DataFrame(rows, columns=["code", "name", "suf"]), "FDR"
        errs.append(f"FDR {len(rows)}")
    except Exception as e:  # noqa: BLE001
        errs.append(f"FDR {e}")
    try:  # naver 시총 순위 전체
        rows = []
        for sosok, suf in [(0, ".KS"), (1, ".KQ")]:
            for page in range(1, 50):
                r = requests.get(f"https://finance.naver.com/sise/sise_market_sum.naver?sosok={sosok}&page={page}",
                                 headers=UA, timeout=20)
                f = re.findall(r'code=(\d{6})"[^>]*class="tltle"[^>]*>([^<]+)<', r.content.decode("euc-kr", "ignore"))
                if not f:
                    break
                rows += [(c, n.strip(), suf) for c, n in f]
        if len(rows) > 2000:
            return pd.DataFrame(rows, columns=["code", "name", "suf"]), "naver"
        errs.append(f"naver {len(rows)}")
    except Exception as e:  # noqa: BLE001
        errs.append(f"naver {e}")
    raise RuntimeError(errs)


def fetch():
    if CACHE.exists():
        return pd.read_csv(CACHE, dtype={"code": str}, parse_dates=["date"]), json.loads((OUT / "meta.json").read_text())
    uni, src = universe()
    uni = uni.drop_duplicates("code")
    syms = [c + s for c, s in zip(uni.code, uni.suf)]
    print(f"universe {len(syms)} from {src}")
    frames = []
    for i in range(0, len(syms), 200):
        chunk = syms[i:i + 200]
        for attempt in range(3):
            try:
                d = yf.download(chunk, start="2026-06-01", auto_adjust=False, group_by="ticker",
                                threads=True, progress=False)
                break
            except Exception as e:  # noqa: BLE001
                print("retry", e); time.sleep(5)
        for s in chunk:
            try:
                x = d[s].dropna(subset=["Close"]).reset_index()
            except KeyError:
                continue
            if x.empty:
                continue
            x.columns = [str(c).lower() for c in x.columns]
            x = x.rename(columns={"adj close": "adjclose"})
            x["code"] = s[:6]
            frames.append(x[["code", "date", "open", "high", "low", "close", "volume"]])
        print(f"{i + len(chunk)}/{len(syms)}")
    df = pd.concat(frames)
    df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
    df = df[(df.open > 0) & (df.volume > 0)]
    names = dict(zip(uni.code, uni.name))
    mkt = dict(zip(uni.code, uni.suf))
    df.to_csv(CACHE, index=False)
    meta = {"src": src, "names": names, "mkt": mkt}
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False))
    return df, meta


# ---------------------------------------------------------------- simulate
def run_trade(h, c, s, above, tp):
    """s: 연속하락 1일째 인덱스. 반환 dict 또는 None.
    h, c: numpy 배열. 하락 판정 down(k) = c[k] < c[k-1]."""
    n = len(c)
    d = lambda k: k < n and c[k] < c[k - 1]  # noqa: E731
    d3, d4, d5, d6 = s + 2, s + 3, s + 4, s + 5
    buys = []
    if above:
        buys.append(d3)
    else:
        if d4 >= n or not d(d4):
            return None  # 4일째 하락 없으면 매수 자체 없음
        buys.append(d4)
    # 일자별 진행
    k = buys[0] + 1
    while True:
        if k >= n:
            return {"status": "open", "buys": len(buys), "buy_days": [int(b) for b in buys]}
        avg = np.mean([c[b] for b in buys])
        tgt = avg * (1 + tp)
        if h[k] >= tgt:
            return {"status": "tp", "exit": tgt, "avg": avg, "buys": len(buys), "exit_day": k,
                    "buy_days": [int(b) for b in buys]}
        if above and len(buys) == 1 and k == d4:
            if d(k):
                buys.append(k); k += 1; continue
            return {"status": "close", "exit": c[k], "avg": avg, "buys": 1, "exit_day": k, "buy_days": buys}
        last = buys[-1]
        if k == last + 1:
            if d(k):
                k += 1; continue  # 하락 지속 → 다음날 종가 청산
            return {"status": "close", "exit": c[k], "avg": avg, "buys": len(buys), "exit_day": k,
                    "buy_days": [int(b) for b in buys]}
        return {"status": "close", "exit": c[k], "avg": avg, "buys": len(buys), "exit_day": k,
                "buy_days": [int(b) for b in buys]}


def main():
    df, meta = fetch()
    names, mktmap = meta["names"], meta["mkt"]
    df = df.sort_values(["code", "date"])
    df["amt"] = df.volume * (df.high + df.low + df.close) / 3
    # KOSPI100 제외 근사: 코스피 종목 중 6/1 이후 평균 거래대금×가격... 대신 캐시 KOSPI200 상위100 사용
    k100 = set(pd.read_csv(ROOT.parent / "data/constituents/KOSPI200.csv", dtype=str).code[:100])
    # 일자별 거래대금 순위 (시장 주목도)
    df["amt_rank"] = df.groupby("date")["amt"].rank(ascending=False)
    evs = []
    for code, g in df.groupby("code"):
        if code in k100 or len(g) < 25:
            continue
        g = g.reset_index(drop=True)
        o, h, l, c, v, a = (g[x].to_numpy(float) for x in ["open", "high", "low", "close", "volume", "amt"])
        dates = g.date.to_numpy()
        ma20 = pd.Series(c).rolling(20, min_periods=20).mean().to_numpy()
        rank = g.amt_rank.to_numpy()
        pc = np.r_[np.nan, c[:-1]]
        base = (a >= 500e8) & (h / pc >= 1.15) & (h / l >= 1.15) & (c / o >= 1.10)
        base_idx = np.where(base)[0]
        used_until = -1
        for b in base_idx:
            if b <= used_until:
                continue
            # 기준봉 다음날부터 WINDOW 안에서 첫 3일 연속하락의 시작점 찾기
            s = None
            for k in range(b + 1, min(len(c) - 2, b + WINDOW)):
                if c[k] < c[k - 1] and c[k + 1] < c[k] and c[k + 2] < c[k + 1]:
                    s = k  # 앞에서부터 훑으므로 k가 곧 연속하락 1일째
                    break
            if s is None:
                continue
            d3 = s + 2
            if pd.Timestamp(dates[d3]) < pd.Timestamp(SIG_FROM) or np.isnan(ma20[d3]):
                continue
            used_until = d3 + 5
            # 연속하락 몇일째인지 (s 이전 하락은 기준봉 이후만 셈) — 3일째 = d3
            above = c[d3] > ma20[d3]
            prior_bases = int(base[max(0, b - 20):b].sum())
            ev = {
                "code": code, "name": names.get(code, ""), "mkt": "KOSPI" if mktmap.get(code) == ".KS" else "KOSDAQ",
                "base_date": str(pd.Timestamp(dates[b]).date()), "d3_date": str(pd.Timestamp(dates[d3]).date()),
                "days_after_base": int(d3 - b),
                "base_amt_eok": round(a[b] / 1e8), "base_rank": int(rank[b]), "base_ret": round(c[b] / pc[b] - 1, 3),
                "prior_bases_20d": prior_bases,
                "drop_from_base_close": round(c[d3] / c[b] - 1, 3),
                "drop_from_base_high": round(c[d3] / h[b] - 1, 3),
                "d3_vol_vs_base": round(v[d3] / v[b], 3),
                "avg_amt_3d_eok": round(a[s:d3 + 1].mean() / 1e8),
                "d3_rank": int(rank[d3]),
                "ma20_gap": round(c[d3] / ma20[d3] - 1, 3),
                "above_ma20": bool(above),
                "d4_down": bool(d3 + 1 < len(c) and c[d3 + 1] < c[d3]),
                "d5_down": bool(d3 + 2 < len(c) and c[d3 + 2] < c[d3 + 1]),
                # 다음날 반등폭 (3일째 종가 기준 4일째 고가/종가)
                "d4_high_ret": round(h[d3 + 1] / c[d3] - 1, 4) if d3 + 1 < len(c) else np.nan,
                "d4_close_ret": round(c[d3 + 1] / c[d3] - 1, 4) if d3 + 1 < len(c) else np.nan,
                "d5_high_ret_from_d4": round(h[d3 + 2] / c[d3 + 1] - 1, 4) if d3 + 2 < len(c) else np.nan,
            }
            for tp in TPS:
                r = run_trade(h, c, s, above, tp)
                key = f"tp{int(tp*100)}"
                if r is None:
                    ev[f"{key}_status"] = "nobuy"
                    continue
                ev[f"{key}_status"] = r["status"]
                ev[f"{key}_buys"] = r["buys"]
                if r["status"] != "open":
                    ret = r["exit"] / r["avg"] - 1 - COST
                    ev[f"{key}_ret"] = round(ret, 4)
                    ev[f"{key}_exit_date"] = str(pd.Timestamp(dates[r["exit_day"]]).date())
            evs.append(ev)
    ev = pd.DataFrame(evs)
    ev.to_csv(OUT / "events.csv", index=False, encoding="utf-8-sig")
    print(f"events {len(ev)}")
    print(ev.head(30).to_string())
    (OUT / "summary.json").write_text(json.dumps({"src": meta["src"], "events": len(ev),
                                                   "last_date": str(df.date.max().date())}, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
