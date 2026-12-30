"""240분봉 3단 판정 테스트 (네트워크 없음). 실행: python -m tests.test_step3_watch
백테스트 신호와의 대조(미국 60분봉, 12/30)는 HANDOFF_step3.md 참고"""
import numpy as np
import pandas as pd

from screener import step3_watch as s3

C = dict(s3.DEFAULTS)


def kr60(closes, vols):
    """하루 7개(09~15시) 60분봉"""
    n = len(closes) // 7
    ix = pd.DatetimeIndex([d + pd.Timedelta(hours=9 + k) for d in pd.bdate_range("2026-06-01", periods=n) for k in range(7)])
    c = np.asarray(closes, float)
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"Open": o, "High": np.maximum(o, c), "Low": np.minimum(o, c), "Close": c, "Volume": np.asarray(vols, float)}, index=ix)


def info(x):
    d = x.groupby(x.index.normalize()).agg(Open=("Open", "first"), High=("High", "max"), Low=("Low", "min"), Close=("Close", "last"), Volume=("Volume", "sum"))
    return s3.day_info(d)


def judge(x):
    return s3.evaluate("KR", x, info(x), x.index[-1].normalize() + pd.Timedelta(hours=16, minutes=40), C)


def test_indicators():
    rg = np.random.default_rng(0)
    c = 100 + rg.normal(0, 1, 200).cumsum()
    h, lo, v = c + 1, c - 1, rg.uniform(1, 9, 200)
    e = pd.Series(np.diff(c))
    u, d = e.clip(lower=0), (-e).clip(lower=0)
    a, b = u[:14].mean(), d[:14].mean()
    for i in range(14, 199):
        a, b = (a * 13 + u[i]) / 14, (b * 13 + d[i]) / 14
    assert abs(s3.rsi(c)[-1] - (100 - 100 / (1 + a / b))) < 1e-9
    tp = (h + lo + c) / 3
    p = sum(tp[i] * v[i] for i in range(186, 200) if tp[i] > tp[i - 1])
    q = sum(tp[i] * v[i] for i in range(186, 200) if tp[i] < tp[i - 1])
    assert abs(s3.mfi(h, lo, c, v)[-1] - 100 * p / (p + q)) < 1e-9


def flat(days):
    return list(100 + 0.4 * np.sin(np.arange(days * 7) * 1.3))


def test_pass():
    down = list(np.linspace(100, 70, 8 * 7))          # 8거래일 내내 하락 → RSI·MFI 모두 바닥
    x = kr60(flat(60) + down, [1000] * (68 * 7))
    r = judge(x)
    assert r["stage"] in ("pass", "late") and r["touch"]["env"] and r["rsi"] < 30 and r["mfi"] < 10, r


def test_none_when_flat():
    x = kr60(flat(68), [1000] * (68 * 7))
    assert judge(x) is None


def test_ban():
    """오르내리던 종목이 거래량이 터지며 하단을 건드림 → MFI 만 급락하고 RSI 는 30 이상 → 금지"""
    c = [101, 101, 101, 101, 99, 99, 99] * 67 + [98, 98, 98, 98, 95, 95, 95]
    x = kr60(c, [1000] * (67 * 7) + [200000] * 7)
    r = judge(x)
    assert r["stage"] == "ban" and r["mfi"] < 10 and r["rsi"] >= 30 and r["touch"]["ago"] == 0, r


def test_unfinished_bar():
    """13시 봉이 끝나기 전에는 오전 봉까지만 쓴다"""
    x = kr60(flat(60) + list(np.linspace(100, 70, 56)), [1000] * (68 * 7))
    x = x.iloc[:-1]
    r = s3.evaluate("KR", x, info(x), x.index[-1].normalize() + pd.Timedelta(hours=15, minutes=10), C)
    assert r["bar"].endswith("13:00") and r["touch"]["ago"] == 0


def test_last_end():
    f = lambda m, t: s3.last_end(m, pd.Timestamp(t), C)
    assert f("KR", "2026-12-30 13:10") == "2026-12-29 15:30" and f("KR", "2026-12-30 13:30") == "2026-12-30 13:00"
    assert f("KR", "2026-12-30 16:40") == "2026-12-30 15:30"
    assert f("US", "2026-12-31 02:20") == "2026-12-30 22:00" and f("US", "2026-12-31 02:40") == "2026-12-31 02:00"


def test_holiday():
    assert s3.us_next_day(pd.Timestamp("2026-12-24")) == pd.Timestamp("2026-12-28")
    assert s3.us_next_day(pd.Timestamp("2026-12-31")) == pd.Timestamp("2027-01-04")


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
