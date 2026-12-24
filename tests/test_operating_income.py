"""국장 분기 영업이익 행 선택 검사 (네트워크 없음): python tests/test_operating_income.py
야후가 "Operating Income" 칸에 매출총이익을 넣은 분기에서 공시된 영업이익을 쓰는지 본다."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from screener import fundamentals as F  # noqa: E402

COLS = pd.to_datetime(["2025-09-30", "2026-09-30"])


def table(reported):
    """셀트리온 2025·2026년 3분기 실제 값 (원)"""
    return pd.DataFrame({
        "Total Revenue": [1028969076480, 1575548262970], "Gross Profit": [626105521080, 954778489000],
        "Operating Income": [301411957360, 954778489000], "Total Operating Income As Reported": reported,
    }, index=COLS).T


def test_kr_uses_reported():
    q = F._table(table([301411957350, 525283251000]), quarterly=True, op_rows=F.OP_ROWS_KR)
    assert q[-1]["period"] == "2026Q3" and round(q[-1]["op"] / q[-1]["revenue"], 3) == 0.333, q


def test_falls_back_when_reported_missing():
    q = F._table(table([None, 525283251000]), quarterly=True, op_rows=F.OP_ROWS_KR)
    assert q[0]["op"] == 301411957360, q


def test_us_unchanged():
    q = F._table(table([1, 2]), quarterly=True)
    assert q[0]["op"] == 301411957360, q


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("통과", k)
