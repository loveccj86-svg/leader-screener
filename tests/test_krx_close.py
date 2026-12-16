"""네이버 일봉 보정 검사 (네트워크 없음): python tests/test_krx_close.py
fchart = 수정주가, 일별시세 = 원주가인 상태에서 시·고·저·종·거래량이 같은 기준으로 남는지 본다."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from screener import prices  # noqa: E402

DAYS = pd.bdate_range("2026-06-24", periods=6)      # 권리락일 = DAYS[4] (2026-06-30)


def run(adj, raw, last=None):
    """adj: [(시,고,저,종,거래량)] 수정주가 일봉 / raw: {i: (원주가 종가, 원주가 기준가)}"""
    d = pd.DataFrame(adj, columns=["Open", "High", "Low", "Close", "Volume"], index=DAYS[:len(adj)], dtype=float)
    prices.naver_prev_close = lambda code, rows: {DAYS[i]: v for i, v in raw.items()}
    prices.naver_regular_close = lambda code, day: last
    return prices.krx_close_fix(prices.fill_halts(d), "000500")


def ok(d):
    top, bot = d[["Open", "Close"]].max(axis=1), d[["Open", "Close"]].min(axis=1)
    assert (d["High"] >= top).all() and (d["Low"] <= bot).all(), d
    assert ((d[["Open", "High", "Low"]].div(d["Close"], axis=0) - 1).abs() < 0.3).all().all(), d


def test_bonus_issue():
    """가온전선 무상증자(1→1.8배, 권리락 6/30, 기준가 190,600)"""
    d = run([(182542, 184487, 166149, 173095, 184323), (177541, 177819, 162537, 165872, 120647),
             (171151, 190877, 157258, 182820, 399897), (183098, 196434, 178097, 190600, 234580),
             (240000, 244000, 210500, 233500, 374339), (262000, 303500, 257000, 300500, 575905)],
            {0: (311500, 331500), 1: (298500, 311500), 2: (329000, 298500), 3: (343000, 329000),
             4: (233500, 190600), 5: (300500, 233500)}, last=300500)
    ok(d)
    assert np.allclose(d["Close"], [173095, 165872, 182820, 190600, 233500, 300500], rtol=1e-4), d
    assert d["Volume"].iloc[0] == 184323
    assert d["Close"].iloc[3] == 190600                  # 권리락 전날 = 거래소 기준가 (이미 증자 뒤 단위)


def test_reverse_split_and_after_hours():
    """감자·병합(계수 5배)과 시간외 가격 되돌리기가 함께 있을 때"""
    d = run([(5000, 5200, 4900, 5150, 10), (5100, 5300, 5000, 5250, 10), (5300, 5400, 5200, 5300, 10)],
            {0: (1030, 1000), 1: (1050, 1020), 2: (5300, 5200)})
    ok(d)
    assert list(d["Close"]) == [5100, 5200, 5300], d     # 1020×5, 병합일 기준가 5200, 마지막 봉은 그대로


def test_no_event():
    """이벤트 없는 종목은 종가 − 전일대비 그대로"""
    d = run([(100, 105, 99, 104, 10), (104, 108, 103, 107, 10), (107, 110, 106, 109, 10)],
            {0: (104, 100), 1: (107, 103), 2: (109, 106)}, last=108)
    ok(d)
    assert list(d["Close"]) == [103, 106, 108], d


def test_missing_day():
    """일별시세에 없는 날은 계수를 모르므로 원본 그대로 (원주가를 잘못 넣지 않는다)"""
    d = run([(50, 52, 49, 51, 10), (51, 53, 50, 52, 10), (52, 54, 51, 53, 10)], {0: (102, 100), 2: (53, 52)})
    ok(d)
    assert list(d["Close"]) == [51, 52, 53], d


def test_halt():
    """거래정지일(시·고·저 0)은 종가로 채운다"""
    d = run([(100, 105, 99, 104, 10), (0, 0, 0, 104, 0), (0, 0, 0, 104, 0)],
            {0: (104, 100), 1: (104, 104), 2: (104, 104)})
    ok(d)
    assert (d.iloc[1:][["Open", "High", "Low", "Close"]] == 104).all().all(), d


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("통과", k, "-", f.__doc__.splitlines()[0])
