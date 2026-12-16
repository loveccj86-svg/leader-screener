"""강세 대장주 묶음의 EMA60 첫 이탈 반등 (미장·국장) → results_thm/e60b.json, e60b_events.csv.gz
60선 = EMA60 (screener/watch.py 정의: c.ewm(span=60, adjust=False)). 비교로 SMA60도 계산.
무장: 52주 신고가(250일 최고가 갱신)를 만들면 무장, 다시 신고가를 만들면 터치 횟수 0으로 초기화. 고점 후 250거래일까지.
신호 ① 장중: 전날 종가가 전날 60선 위, 오늘 저가가 전날 60선 이하 → 진입가 = min(시가, 전날 60선) (watch.py 지정가 방식)
     ② 종가: 전날 종가가 전날 60선 위, 오늘 종가가 오늘 60선 아래 → 진입가 = 종가
     n = 그 신고가 이후 몇 번째 이탈인지 (1 = 첫 이탈)
묶음(사후 대장 대신 그때 알 수 있던 상위권 전체):
  미장: 27개 테마마다 전날 기준 126일 수익률 상위 4종목, 그리고 나스닥100보다 강한 종목
  국장: 테마 분류가 없어 시장 전체에서 전날 기준 126일 수익률 상위 30종목(60일 평균 거래대금 30억 이상, 소속 지수보다 강함)
결과: 1·2·5·10·20·60일 최고가 반등, 종료 수익, 추가 하락(최저가), 20일 안 최고 도달 일수, 성공(20일 안 +10%),
      표준 매매(20일 안 +10% 지정가 익절, 못 닿으면 20일째 종가, 왕복 0.23%). 비교 기준 = 같은 묶음의 아무 날 종가 진입."""
import glob, json
from pathlib import Path
import numpy as np
import pandas as pd
B = Path(__file__).parent; D = B / "results_thm"
HZ = [1, 2, 5, 10, 20, 60]; COST = 0.0023


def ind(df, ma="ema"):
    c = df.Close.values; h = df.High.values; l = df.Low.values; o = df.Open.values; v = df.Volume.values.astype(float)
    m60 = (df.Close.ewm(span=60, adjust=False).mean() if ma == "ema" else df.Close.rolling(60).mean()).values
    return c, h, l, o, v, m60


def events(tk, df, idxc, idx_e60, member, ma="ema", base_step=5):
    """df: 날짜 인덱스 OHLCV (한 종목). member: 그 종목의 전날 기준 묶음 소속(bool 배열), rank."""
    c, h, l, o, v, m = ind(df, ma); n = len(c)
    if n < 300: return [], []
    hh = pd.Series(h).rolling(250, min_periods=120).max().shift(1).values
    newhi = h > hh
    vol20 = pd.Series(v).rolling(20).mean().shift(1).values
    e60s = pd.Series(m).shift(20).values
    dates = df.index
    out, base = [], []
    last_hi = -10**9; hi_px = np.nan; cnt = {"intra": 0, "close": 0}
    mem, rk = member
    def res(k, ent):
        r = {}
        for z in HZ:
            j = k + z
            if j >= n: r[f"up{z}"] = r[f"ret{z}"] = r[f"dn{z}"] = None; continue
            r[f"up{z}"] = h[k + 1:j + 1].max() / ent - 1; r[f"ret{z}"] = c[j] / ent - 1; r[f"dn{z}"] = l[k + 1:j + 1].min() / ent - 1
        if k + 20 < n:
            seg = h[k + 1:k + 21]; r["tmax"] = int(seg.argmax() + 1)
            hit = np.where(seg >= ent * 1.10)[0]
            r["ok"] = bool(len(hit)); r["std"] = (0.10 if len(hit) else c[k + 20] / ent - 1) - COST
            r["ok5"] = bool((h[k + 1:k + 11] >= ent * 1.05).any())
        else: r["tmax"] = r["ok"] = r["std"] = r["ok5"] = None
        return r
    for k in range(1, n):
        if newhi[k]:
            last_hi = k; hi_px = h[k]; cnt = {"intra": 0, "close": 0}
        if not mem[k] or k - last_hi > 250 or last_hi < 0 or np.isnan(m[k - 1]): 
            continue
        ds = k - last_hi
        if k % base_step == 0 and k + 20 < n:
            base.append(dict(tk=tk, d=dates[k], **res(k, c[k])))
        ctx = None
        if c[k - 1] > m[k - 1]:
            sigs = []
            if l[k] <= m[k - 1]: sigs.append(("intra", min(o[k], m[k - 1])))
            if c[k] < m[k]: sigs.append(("close", c[k]))
            for typ, ent in sigs:
                cnt[typ] += 1
                if ctx is None:
                    ix = idxc.index.get_indexer([dates[k]], method="pad")[0]
                    ctx = dict(idx_up=bool(idxc.iloc[ix] > idx_e60.iloc[ix]) if ix >= 0 else None,
                               idx_dd=float(idxc.iloc[ix] / idxc.iloc[max(0, ix - 250):ix + 1].max() - 1) if ix >= 0 else None)
                out.append(dict(tk=tk, d=dates[k], typ=typ, n=cnt[typ], ent=float(ent), ds=int(ds), rk=int(rk[k]),
                                dd=float(c[k - 1] / hi_px - 1), sl60=float(m[k - 1] / e60s[k - 1] - 1) if e60s[k - 1] == e60s[k - 1] else None,
                                vr=float(v[k] / vol20[k]) if vol20[k] and vol20[k] == vol20[k] else None,
                                depth=float(c[k] / m[k] - 1), **ctx, **res(k, ent)))
    return out, base


def run_us(ma):
    px = pd.read_csv(D / "px.csv.gz"); px = px[px.date <= "2026-12-15"]; px["date"] = pd.to_datetime(px["date"])
    M = json.loads((D / "meta.json").read_text())
    C = px.pivot(index="date", columns="tk", values="Close").sort_index()
    nd = C["^NDX"].dropna(); ne60 = nd.ewm(span=60, adjust=False).mean()
    r126 = C / C.shift(126) - 1; n126 = nd / nd.shift(126) - 1
    ev, bs = [], []
    for th, v in M["themes"].items():
        ts = [t for t in v["tk"] if t in C.columns]
        R = r126[ts]; rank = R.rank(axis=1, ascending=False)
        ok = (rank <= 4) & R.gt(n126.reindex(R.index), axis=0)
        for t in ts:
            g = px[px.tk == t].set_index("date").sort_index()
            g = g[(g.Close > 0) & (g.Low > 0)]
            memb = ok[t].shift(1).reindex(g.index).fillna(False).values.astype(bool)
            rk = rank[t].shift(1).reindex(g.index).fillna(99).values
            memb &= (g.index >= "2010-01-01")
            e, b = events(t, g, nd, ne60, (memb, rk), ma)
            for x in e + b: x["th"] = th
            ev += e; bs += b
    return ev, bs


def run_kr(ma):
    p = pd.concat([pd.read_parquet(f) for f in glob.glob(str(B / "results_b4" / "pxL_*.parquet"))])
    p = p.rename(columns={"o": "Open", "h": "High", "l": "Low", "c": "Close", "v": "Volume"})
    p = p[(p.Close > 0) & (p.Low > 0) & (p.High >= p.Low)]
    meta = pd.read_csv(B / "results_b4" / "meta.csv", dtype={"code": str}); meta["code"] = meta.code.str.zfill(6)
    mk = dict(zip(meta.code, meta.market))
    ix = pd.read_parquet(B / "results_b4" / "idx.parquet"); ix["date"] = pd.to_datetime(ix["date"])
    I = {k: g.set_index("date").Close.sort_index() for k, g in ix.groupby("tk")}
    C = p.pivot(index="date", columns="code", values="Close").sort_index().astype("float32")
    A = (p.assign(a=p.Close * p.Volume).pivot(index="date", columns="code", values="a").sort_index().reindex_like(C)).rolling(60, min_periods=40).mean()
    r126 = C / C.shift(126) - 1
    r126 = r126.where(r126 < 20)  # 이상 가격 제외
    ir = {k: (s / s.shift(126) - 1).reindex(C.index, method="pad") for k, s in I.items()}
    bench = pd.DataFrame({c: ir["^KQ11" if mk.get(c) == "KOSDAQ" else "^KS11"] for c in C.columns})
    elig = (A >= 3e9) & (r126 > bench)
    R = r126.where(elig); rank = R.rank(axis=1, ascending=False)
    ok = rank <= 30
    ev, bs = [], []
    for code, g in p.groupby("code"):
        g = g.set_index("date").sort_index()
        memb = ok[code].shift(1).reindex(g.index).fillna(False).values.astype(bool) & (g.index >= "2010-01-01")
        if not memb.any(): continue
        rk = rank[code].shift(1).reindex(g.index).fillna(99).values
        key = "^KQ11" if mk.get(code) == "KOSDAQ" else "^KS11"
        ic = I[key]; ie = ic.ewm(span=60, adjust=False).mean()
        e, b = events(code, g, ic, ie, (memb, rk), ma, base_step=10)
        for x in e + b: x["th"] = mk.get(code, "")
        ev += e; bs += b
    return ev, bs


def summ(df):
    if not len(df): return None
    r = dict(n=int(len(df)))
    for z in HZ:
        for k in ("up", "ret", "dn"):
            s = df[f"{k}{z}"].dropna()
            if len(s): r[f"{k}{z}"] = float(s.median())
        s = df[f"ret{z}"].dropna()
        if len(s): r[f"pos{z}"] = float((s > 0).mean())
    for k in ("ok", "ok5"):
        s = df[k].dropna(); r[k] = float(s.astype(float).mean()) if len(s) else None
    s = df["std"].dropna()
    if len(s):
        w = s[s > 0]; lo = s[s <= 0]
        r.update(std=float(s.mean()), win=float((s > 0).mean()), pf=float(w.sum() / -lo.sum()) if lo.sum() < 0 else None, worst=float(s.min()))
    s = df["tmax"].dropna(); r["tmax"] = float(s.median()) if len(s) else None
    r["up20m"] = float(df.up20.dropna().mean()) if df.up20.notna().any() else None
    return r


def splits(E0):
    out = {}
    E = E0[E0.n == 1]  # 순번 외 조건은 첫 이탈만
    def add(name, key, mask):
        out.setdefault(name, []).append(dict(k=key, **(summ(E[mask]) or {"n": 0})))
    def add0(key, mask):
        out.setdefault("이탈 순번", []).append(dict(k=key, **(summ(E0[mask]) or {"n": 0})))
    add0("1번째", E0.n == 1); add0("2번째", E0.n == 2); add0("3번째 이상", E0.n >= 3)
    add("지수 국면", "지수 60선 위(상승)", E.idx_up == True)  # noqa: E712
    add("지수 국면", "지수 60선 아래(하락·조정)", E.idx_up == False)  # noqa: E712
    add("지수 국면", "지수 고점 대비 -10% 이상 조정", E.idx_dd <= -0.10)
    add("60선 기울기(이탈 직전 20일)", "+5% 이상", E.sl60 >= 0.05); add("60선 기울기(이탈 직전 20일)", "0~+5%", (E.sl60 >= 0) & (E.sl60 < 0.05)); add("60선 기울기(이탈 직전 20일)", "하락", E.sl60 < 0)
    for a, b, lab in ((-1, -0.30, "-30% 이상"), (-0.30, -0.20, "-20~-30%"), (-0.20, -0.10, "-10~-20%"), (-0.10, 0.01, "-10% 이내")):
        add("고점 대비 낙폭(전날)", lab, (E.dd > a) & (E.dd <= b))
    add("이탈 당일 거래량(20일 평균 대비)", "1배 미만", E.vr < 1); add("이탈 당일 거래량(20일 평균 대비)", "1~2배", (E.vr >= 1) & (E.vr < 2)); add("이탈 당일 거래량(20일 평균 대비)", "2배 이상", E.vr >= 2)
    add("이탈폭(종가/60선)", "-2% 이내", E.depth > -0.02); add("이탈폭(종가/60선)", "-2~-5%", (E.depth <= -0.02) & (E.depth > -0.05)); add("이탈폭(종가/60선)", "-5% 넘게", E.depth <= -0.05)
    add("신고가 후 경과일", "60일 이내", E.ds <= 60); add("신고가 후 경과일", "61~250일", E.ds > 60)
    for v in (1, 2, 3, 4): add("묶음 안 순위(전날)", f"{v}위", E.rk == v)
    add("묶음 안 순위(전날)", "5위 이하(국장)", E.rk >= 5)
    up = E.sl60 >= 0.05; hold = E.depth > -0.02; calm = E.vr < 2; corr = E.idx_dd <= -0.05
    G = "조합(첫 이탈)"
    add(G, "그날 종가가 60선 -2% 안쪽", hold)
    add(G, "종가 -2% 안쪽 + 거래량 2배 미만", hold & calm)
    add(G, "종가 -2% 안쪽 + 60선 기울기 +5% 이상", hold & up)
    add(G, "종가 -2% 안쪽 + 기울기 +5% + 거래량 2배 미만", hold & up & calm)
    add(G, "위 3개 + 지수 고점 대비 -5% 이상 조정 중", hold & up & calm & corr)
    add(G, "반대: 종가가 60선 -2% 넘게 아래", ~hold)
    return out


res = {}
for mkt, fn in (("US", run_us), ("KR", run_kr)):
    for ma in ("ema", "sma"):
        ev, bs = fn(ma)
        E = pd.DataFrame(ev); Bs = pd.DataFrame(bs)
        if ma == "ema":
            E.to_csv(D / f"e60b_{mkt}.csv.gz", index=False)
        r = {"base": summ(Bs)}
        for typ in ("intra", "close"):
            x = E[E.typ == typ]
            r[typ] = {"all": summ(x), "first": summ(x[x.n == 1]), "first_up": summ(x[(x.n == 1) & (x.idx_up == True)]),  # noqa: E712
                      "first_dn": summ(x[(x.n == 1) & (x.idx_up == False)]), "split": splits(x) if ma == "ema" else None}  # noqa: E712
            if ma == "ema":
                f = x[(x.n == 1)].sort_values("std").head(10)
                r[typ]["worst"] = [dict(tk=a.tk, d=str(a.d)[:10], th=a.th, std=a.std, dn20=a.dn20, dd=a.dd) for a in f.itertuples()]
                f = x[(x.n == 1)].sort_values("d").tail(15)
                r[typ]["recent"] = [dict(tk=a.tk, d=str(a.d)[:10], th=a.th, up5=a.up5, up20=a.up20, ret20=a.ret20, dn20=a.dn20, n=a.n) for a in f.itertuples()]
        res[f"{mkt}_{ma}"] = r
        print(mkt, ma, "events", len(E), "base", len(Bs))
        for typ in ("intra", "close"):
            print(" ", typ, {k: round(v, 3) if isinstance(v, float) else v for k, v in (r[typ]["first"] or {}).items() if k in ("n", "up5", "up20", "ret20", "dn20", "ok", "std", "win", "pf", "tmax")})
        print("  base", {k: round(v, 3) if isinstance(v, float) else v for k, v in (r["base"] or {}).items() if k in ("n", "up5", "up20", "ret20", "dn20", "ok", "std", "win", "pf")})
json.dump(res, open(D / "e60b.json", "w"), ensure_ascii=False, default=lambda o: None if o != o else o)
