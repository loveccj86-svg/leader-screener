"""60EMA 이탈 후 K일 안에 종가 회복 실패 → 추세 하락으로 이어지나"""
import json, sys, numpy as np, pandas as pd
src = sys.argv[1]
raw = pd.read_csv(src)
START = '1990-01-01'
out = {}

def prep(tk):
    x = raw[raw.tk == tk].copy()
    x = x[x.Close > 0]
    x.index = pd.to_datetime(x.date)
    df = pd.DataFrame({'c': x.Close, 'h': x.High, 'l': x.Low})
    # 고저가 없는 옛 구간은 종가로
    df.loc[df.h <= 0, 'h'] = df.c; df.loc[df.l <= 0, 'l'] = df.c
    df['e'] = df.c.ewm(span=60, adjust=False).mean()
    return df

def analyze(tk, K, minabove=10, start=START):
    df = prep(tk)
    c, h, l, e = df.c.values, df.h.values, df.l.values, df.e.values
    idx = df.index; n = len(df)
    above = c >= e
    rows = []
    run = 0
    i0 = np.searchsorted(idx, pd.Timestamp(start)) + 60
    i = max(i0, 1)
    while i < n:
        if above[i - 1]:
            run = run + 1 if i - 1 > 0 and above[i - 1] else 1
        if above[i - 1] and not above[i]:
            # 직전 연속 위 일수
            r = 0; j = i - 1
            while j >= 0 and above[j]: r += 1; j -= 1
            if r >= minabove:
                d = i + K  # 판단일 (이탈 후 K거래일 종가)
                if d >= n: break
                rec = None
                for t in range(i + 1, d + 1):
                    if above[t]: rec = t; break
                touched = any(h[t] >= e[t] for t in range(i + 1, d + 1))
                near = any(h[t] >= e[t] * 0.99 for t in range(i + 1, d + 1))
                row = dict(date=str(idx[i].date()), ddate=str(idx[d].date()), dist=c[i] / e[i] - 1,
                           rec=rec is not None, rec_day=(rec - i) if rec else None,
                           touched=bool(touched), near=bool(near), ddist=c[d] / e[d] - 1)
                # 판단일 종가 기준 이후 성과
                for H in (20, 60, 120):
                    if d + H < n:
                        row[f'r{H}'] = c[d + H] / c[d] - 1
                        row[f'dd{H}'] = l[d + 1:d + H + 1].min() / c[d] - 1
                        row[f'es{H}'] = e[d + H] / e[d] - 1  # 60EMA 자체 방향
                    else:
                        row[f'r{H}'] = row[f'dd{H}'] = row[f'es{H}'] = None
                # 다음 회복까지 기간 (판단일 이후 처음 종가>=EMA)
                t = d + 1
                while t < n and not above[t]: t += 1
                row['back'] = (t - d) if t < n else None
                # 이탈일 종가 기준 이후 바닥 (다시 회복 전까지)
                seg_end = t if t < n else n
                row['low_to_back'] = l[i:seg_end].min() / c[i] - 1
                rows.append(row)
        i += 1
    return pd.DataFrame(rows), df

def summ(R):
    if len(R) == 0: return dict(n=0)
    o = dict(n=len(R))
    for H in (20, 60, 120):
        g = R.dropna(subset=[f'r{H}'])
        o[f'n{H}'] = len(g)
        o[f'r{H}'] = g[f'r{H}'].mean(); o[f'r{H}m'] = g[f'r{H}'].median()
        o[f'w{H}'] = (g[f'r{H}'] > 0).mean()
        o[f'dd{H}'] = g[f'dd{H}'].mean()
        o[f'p10_{H}'] = (g[f'dd{H}'] <= -0.10).mean()
        o[f'esneg{H}'] = (g[f'es{H}'] < 0).mean()
    o['back_med'] = R.back.median(); o['back_mean'] = R.back.mean()
    o['back40'] = (R.back.dropna() >= 40).mean()
    o['big10'] = (R.low_to_back <= -0.10).mean(); o['big20'] = (R.low_to_back <= -0.20).mean()
    return o

def base(tk, start=START):
    df = prep(tk); D = df[df.index >= start]
    c, l = df.c.values, df.l.values; n = len(df)
    pos = np.searchsorted(df.index, D.index)
    o = {}
    for H in (20, 60, 120):
        ok = pos[pos + H < n]
        r = c[ok + H] / c[ok] - 1
        dd = np.array([l[p + 1:p + H + 1].min() / c[p] - 1 for p in ok])
        o[f'r{H}'] = r.mean(); o[f'w{H}'] = (r > 0).mean(); o[f'dd{H}'] = dd.mean(); o[f'p10_{H}'] = (dd <= -0.1).mean()
    return o

def strat(tk, K, start=START, cost=0.00115):
    """이탈 후 K일째 종가가 아직 EMA 아래면 다음날 팔고, 종가가 EMA 위로 오면 다음날 산다"""
    df = prep(tk)
    c, e = df.c.values, df.e.values; n = len(df)
    above = c >= e
    pos = np.ones(n, bool); hold = True; below_run = 0
    for i in range(n):
        below_run = 0 if above[i] else below_run + 1
        if hold and below_run >= K: hold = False
        elif not hold and above[i]: hold = True
        pos[i] = hold
    ret = np.r_[0, c[1:] / c[:-1] - 1]
    p = np.r_[1, pos[:-1]].astype(float)
    tr = np.abs(np.diff(np.r_[1, p]))
    r = p * ret - tr * cost
    m = df.index >= start
    def met(x):
        eq = np.cumprod(1 + x); yrs = len(x) / 252
        return dict(cagr=eq[-1] ** (1 / yrs) - 1, mdd=(eq / np.maximum.accumulate(eq) - 1).min())
    o = met(r[m]); o['inmkt'] = p[m].mean(); o['trades'] = int(tr[m].sum() / 2); o['bh'] = met(ret[m])
    return o, np.cumprod(1 + r[m]), np.cumprod(1 + ret[m])

res = {}
for tk in ('^IXIC', '^GSPC', '^SOX'):
    if tk not in set(raw.tk): continue
    df = prep(tk)
    st = START if df.index[0] < pd.Timestamp('1990-01-01') else str(df.index[60].date())
    T = dict(start=st, end=str(df.index[-1].date()), base=base(tk, st), K={})
    for K in (3, 5, 10):
        R, _ = analyze(tk, K, start=st)
        fail = R[~R.rec]; ok = R[R.rec]
        T['K'][K] = dict(all=summ(R), fail=summ(fail), ok=summ(ok),
                         fail_touch=summ(fail[fail.touched]), fail_notouch=summ(fail[~fail.touched]),
                         fail_near=summ(fail[fail.near]),
                         strat=strat(tk, K, st)[0])
        if K == 5: T['events5'] = R.to_dict('records')
    # 현재 상태
    c, e = df.c.values, df.e.values
    j = len(df) - 1; k = 0
    while j >= 0 and c[j] < e[j]: k += 1; j -= 1
    T['now'] = dict(date=str(df.index[-1].date()), c=c[-1], e=e[-1], dist=c[-1] / e[-1] - 1, below_days=k,
                    broke=str(df.index[j + 1].date()) if k else None)
    res[tk] = T
json.dump(res, open(sys.argv[2], 'w'), default=lambda x: None if x is None or (isinstance(x, float) and np.isnan(x)) else float(x), ensure_ascii=False, indent=1)

def pct(x): return '—' if x is None or (isinstance(x, float) and np.isnan(x)) else f'{x*100:+.1f}%'
for tk, T in res.items():
    print('=====', tk, T['start'], '~', T['end'], 'now', T['now'])
    b = T['base']; print('아무날 r20 %s r60 %s w60 %.0f%% dd60 %s p10_60 %.0f%%' % (pct(b['r20']), pct(b['r60']), b['w60']*100, pct(b['dd60']), b['p10_60']*100))
    for K, G in T['K'].items():
        print(f'--K={K}')
        for g in ('ok', 'fail', 'fail_touch', 'fail_notouch'):
            s = G[g]
            if s['n'] == 0: print(g, 0); continue
            print(f"{g:13s} n={s['n']:3d} r20 {pct(s['r20'])} r60 {pct(s['r60'])}(med {pct(s['r60m'])}) w60 {s['w60']*100:.0f}% dd60 {pct(s['dd60'])} p10 {s['p10_60']*100:.0f}% r120 {pct(s['r120'])} EMA60하락(60일뒤) {s['esneg60']*100:.0f}% 회복중앙 {s['back_med']} 40일+ {s['back40']*100:.0f}% 회복전-10% {s['big10']*100:.0f}% -20% {s['big20']*100:.0f}%")
        s = G['strat']; print('전략', {k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items() if k != 'bh'}, 'BH', {k: round(v, 3) for k, v in s['bh'].items()})
