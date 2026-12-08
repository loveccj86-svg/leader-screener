"""봇4 기준봉 연속하락 — 3·4·5일째 종가 분할매수 / 멈춘날 종가 절반매도 / 멈춘날 저가 이탈 손절 엔진.

규칙 (Jin 2026-12-09):
  * 하락일 = 종가 < 전일 종가. 연속하락 3·4·5일째 종가에 같은 금액씩 매수 (entries 로 차수 선택)
  * 6일째 이후 계속 하락하면 추가매수 없이 보유
  * 고정 % 손절: 평단 대비 장중 터치 (시가가 이미 아래면 시가 체결). 같은 날 매수와 겹치면 손절 먼저
  * 멈춘날(첫 비하락일) 종가에 절반 매도
  * 남은 절반: 다음날부터 멈춘날 저가를 이탈하면 장중 손절 (갭하락이면 시가)
               최대 MAXH 거래일 보유 후 종가 청산 / 선택: 절반의 익절가 tp2
  * 비용: 왕복 0.23%
"""
import numpy as np

COST = 0.0023
MAXH = 20


def find_streak(c, s0, end):
    """s0 이후 첫 하락일부터의 연속하락 길이. 반환 (start, length)."""
    i = s0
    while i < end and not c[i] < c[i - 1]:
        i += 1
    if i >= end:
        return None, 0
    n = 0
    j = i
    while j < end and c[j] < c[j - 1]:
        n += 1
        j += 1
    return i, n


def simulate(o, h, l, c, s, entries=(3, 4, 5), sl=None, tp2=None, maxh=MAXH, half=0.5,
             sl_close=False, lvl=None, max_streak=None, be=None):
    """s = 연속하락 1일째 인덱스. 반환 dict 또는 None(진입 안 됨).

    events: [(idx, kind, price)] kind: B1/B2/B3, HALF, STOP(%손절), LOWBRK(멈춘날저가 이탈), TP, TIME
    """
    n = len(c)
    first = s + min(entries) - 1
    # 진입일까지 연속하락이어야 함
    for k in range(s, first + 1):
        if k >= n or not c[k] < c[k - 1]:
            return None
    qty = 0.0
    bq = 0.0
    cost = 0.0
    ev = []
    realized = 0.0  # 매도대금 합
    sold = 0.0
    i = first
    stop_px = None
    halt = None
    mfe_hi = -np.inf
    be_on = False
    bought = 0
    while i < n:
        day = i - s + 1  # 연속하락 몇 일째 (진입 구간에서만 의미)
        if qty > 0 and i > first:
            avg = cost / bq  # 매수분 기준 평단 (절반 매도 후에도 유지)
            lv = avg * (1 - sl) if sl else -np.inf
            if lvl is not None:
                lv = max(lv, lvl)
            if sl_close and halt is None:
                # 종가 손절: 장중 터치 무시, 종가가 손절선 아래면 종가 청산
                if c[i] <= lv:
                    realized += qty * c[i]
                    sold += qty
                    ev.append((i, "STOP", c[i]))
                    qty = 0
                    break
                lv = -np.inf
            if halt is not None:
                lv = max(lv, l[halt])
                if be is not None and be_on:
                    lv = max(lv, avg)
                brk_kind = "LOWBRK" if l[halt] >= (avg * (1 - sl) if sl else -np.inf) else "STOP"
                if be is not None and be_on and avg > l[halt]:
                    brk_kind = "BE"
            else:
                brk_kind = "STOP"
            # 손절 체크 (불리한 방향 먼저)
            hit = l[i] < lv if brk_kind == "LOWBRK" else l[i] <= lv
            if hit:
                px = min(o[i], lv)
                realized += qty * px
                sold += qty
                ev.append((i, brk_kind, px))
                qty = 0
                break
            if halt is not None:
                mfe_hi = max(mfe_hi, h[i])
                if be is not None and h[i] >= avg * (1 + be):
                    be_on = True  # 다음날부터 평단 청산선 적용
                if tp2 and h[i] >= avg * (1 + tp2):
                    px = max(o[i], avg * (1 + tp2))
                    realized += qty * px
                    sold += qty
                    ev.append((i, "TP", px))
                    qty = 0
                    break
                if i - halt >= maxh:
                    realized += qty * c[i]
                    sold += qty
                    ev.append((i, "TIME", c[i]))
                    qty = 0
                    break
        if halt is None:
            down = c[i] < c[i - 1]
            if max_streak and down and day >= max_streak and qty > 0:
                realized += qty * c[i]
                sold += qty
                ev.append((i, "CUT", c[i]))
                qty = 0
                break
            if down and day in entries and day >= min(entries):
                # 같은 금액씩 매수 (금액 1)
                q = 1.0 / c[i]
                qty += q
                bq += q
                cost += 1.0
                bought += 1
                ev.append((i, f"B{day - 2}", c[i]))
            elif not down and qty > 0:
                halt = i
                mfe_hi = h[i]
                if be is not None and h[i] >= (cost / bq) * (1 + be):
                    be_on = True
                if half > 0:
                    q = qty * half
                    realized += q * c[i]
                    sold += q
                    qty -= q
                    ev.append((i, "HALF", c[i]))
                if qty <= 1e-12:
                    break
            elif not down and qty == 0:
                return None
        i += 1
    if qty > 0:  # 데이터 끝 — 미청산은 마지막 종가로 평가
        realized += qty * c[n - 1]
        ev.append((n - 1, "OPEN", c[n - 1]))
        qty = 0
    if bought == 0:
        return None
    ret = realized / cost - 1 - COST
    avg_cost = cost / sum(1.0 / p for (_, k, p) in ev if k.startswith("B"))
    exit_i = ev[-1][0]
    mae = min(l[first:exit_i + 1]) / avg_cost - 1
    return dict(ret=ret, n_buy=bought, avg=avg_cost, halt=halt, exit_i=exit_i, last=ev[-1][1],
                mfe_after_halt=(mfe_hi / avg_cost - 1) if halt is not None else np.nan,
                halt_ret=(c[halt] / avg_cost - 1) if halt is not None else np.nan,
                mae=mae, events=ev, open_end=ev[-1][1] == "OPEN")


def stats(r):
    r = np.asarray(r, float)
    r = r[~np.isnan(r)]
    if len(r) == 0:
        return dict(n=0, win=np.nan, avg=np.nan, med=np.nan, pf=np.nan, aw=np.nan, al=np.nan)
    w = r[r > 0]
    lo = r[r <= 0]
    pf = w.sum() / -lo.sum() if lo.sum() < 0 else np.inf
    return dict(n=len(r), win=len(w) / len(r), avg=r.mean(), med=np.median(r), pf=pf,
                aw=w.mean() if len(w) else 0, al=lo.mean() if len(lo) else 0)
