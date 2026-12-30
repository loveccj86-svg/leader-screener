"""신규 상장 급등 판정 테스트 (네트워크 없음). 실행: python -m tests.test_ipo_watch"""
from screener.ipo_watch import analyze, conf

C = conf({})
T = [f"2026-12-{d:02d}" for d in range(1, 29)]


def an(bars):
    o, h, l, c = zip(*bars)
    return analyze(T[:len(bars)], o, h, l, c, C)


def test_bull_first():
    a = an([(100, 130, 100, 120), (120, 140, 118, 135), (136, 160, 130, 150), (150, 150, 120, 125)])
    assert a["run"] == 3 and not a["bear0"] and abs(a["surge"] - 0.6) < 1e-9 and a["peak"] == 160


def test_bear_first():
    """제논 2026-12-24 상장: 첫날 음봉, 둘째 날부터 3일 연속 상승"""
    z = [(25300, 28800, 17310, 22850), (26400, 29700, 26350, 29700), (34200, 38600, 33400, 38600), (46000, 50100, 45650, 50100)]
    a = an(z)
    assert a["bear0"] and a["run"] == 3 and a["peak"] == 50100 and a["levels"]["-50"] == 25050 and a["state"] == "급등 중"
    assert an(z[:3]) is None                                     # 아직 이틀뿐


def test_bear_not_surge():
    assert an([(100, 105, 80, 90), (90, 95, 88, 92), (92, 99, 91, 95), (95, 110, 94, 100)]) is None     # +30% 못 채움
    assert an([(100, 105, 80, 90), (90, 95, 80, 85), (85, 150, 85, 140), (140, 170, 140, 160), (160, 190, 160, 180)]) is None     # 둘째 날 하락


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
