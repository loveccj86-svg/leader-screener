"""과거 주도주 탭 데이터 생성 → docs/data/past_leaders.json

입력 (backtest-ema60 브랜치 backtest/results_leaders/ 의 파일들이 있는 폴더):
  leaders.csv            국장 사이클별 대표 종목 (수동 선정)
  scan_leaders.csv       국장 전종목 스캔 전체 구간
  leaders_set.csv        국장 스캔 중 연구 조건 통과 구간 (리서치 1-2)
  us_scan_leaders.csv    미장 스캔 전체 구간
  us_leaders_set.csv     미장 스캔 중 연구 조건 통과 구간 (리서치 1-3)
  leaders_px.csv.gz / us_leaders_px.csv.gz   일봉 (지수 ^KS11 ^KQ11 ^GSPC ^IXIC 포함)

실행: python reference/build_past_leaders.py <results_leaders 폴더> [docs/data/past_leaders.json]

연도별 지수 장세: 그해 연간 수익률(전년 마지막 종가 → 그해 마지막 종가)
  +10% 이상 상승장 · -10% 이하 하락장 · 그 사이 횡보장
"""
import json
import os
import sys

import pandas as pd

UP, DOWN = 10.0, -10.0

# 리서치 1-2 (국장 스캔 대표) — 사이클, 이름, 배수, 지수대비, 테마
KR_REP = """
2009~11|에스엠|20.5|20.5|엔터
2009~11|메디포스트|20.2|18.8|줄기세포
2009~11|광무|21.6|13.6|
2011~13|안랩|10.2|9.7|보안·안철수 테마
2011~13|디아이|14.7|12.7|반도체 검사장비
2011~13|미래산업|9.5|8.1|안철수 테마
2014~15|리더스코스메틱|40.0|26.1|화장품
2014~15|코리아나|15.0|10.3|화장품
2014~15|영진약품|15.3|15.0|제약
2014~15|셀루메드|9.0|7.2|바이오
2016~18|텔콘RF제약|29.8|27.2|바이오
2016~18|우리기술투자|22.5|18.4|비트코인·VC
2016~18|네이처셀|18.8|12.5|줄기세포
2016~18|신라젠|17.1|13.4|항암 바이오
2016~18|케이엠더블유|13.7|14.1|5G 장비
2016~18|대아티아이|9.3|7.3|남북경협(철도)
2016~18|아난티|7.3|7.0|남북경협(금강산)
2016~18|한진칼|7.1|8.6|경영권 분쟁
2019~21|한국비엔씨|64.1|27.1|코로나 치료제
2019~21|위메이드맥스|48.6|21.6|P2E 게임
2019~21|엑세스바이오|39.8|29.6|코로나 진단
2019~21|진원생명과학|28.8|19.1|코로나 백신
2019~21|HS효성첨단소재|20.6|9.8|탄소섬유
2019~21|바이오니아|19.8|9.9|코로나 진단
2019~21|덱스터|19.0|8.2|메타버스(VFX)
2019~21|컴투스홀딩스|17.7|7.6|P2E 게임
2019~21|두산퓨얼셀|16.6|7.8|수소 연료전지
2019~21|알서포트|16.3|12.5|원격근무
2019~21|대주전자재료|15.2|6.5|2차전지 음극재
2019~21|대한전선|13.0|5.9|전선
2019~21|현대바이오|11.9|9.6|코로나 치료제
2019~21|SK케미칼|11.9|7.3|백신
2019~21|에이스테크|11.4|8.3|5G 안테나
2021~23|하이드로리튬|48.9|47.4|리튬
2021~23|포스코DX|16.3|14.4|2차전지 자동화
2021~23|제룡전기|16.2|14.6|변압기
2021~23|STX|14.2|12.4|리튬 트레이딩
2021~23|셀바스AI|12.6|14.6|AI
2021~23|동운아나텍|10.7|10.6|팹리스
2021~23|미래나노텍|10.0|11.2|
2021~23|포스코엠텍|9.1|7.6|2차전지(포스코그룹)
2021~23|엔켐|9.0|7.5|2차전지 전해액
2021~23|이수화학|8.1|9.4|2차전지 소재
2022~24|신성델타테크|25.8|20.2|초전도체
2022~24|씨씨에스|16.3|12.3|초전도체
2022~24|루닛|14.8|10.6|의료 AI
2022~24|제주반도체|11.4|9.3|온디바이스 AI 메모리
2022~24|가온칩스|9.7|7.2|AI반도체 디자인하우스
2022~24|삼천당제약|8.8|6.7|바이오시밀러
2022~24|와이씨|8.5|6.6|HBM 테스터
2022~24|HPSP|6.1|5.4|반도체 장비
2024~26 반도체 소부장|대한광통신|75.7|46.6|광통신
2024~26 반도체 소부장|성호전자|66.6|37.7|
2024~26 반도체 소부장|원익홀딩스|23.7|16.9|반도체 장비(지주)
2024~26 반도체 소부장|브이엠|22.2|15.0|반도체 장비
2024~26 반도체 소부장|테스|19.1|12.9|반도체 장비
2024~26 반도체 소부장|심텍|19.1|13.0|반도체 기판
2024~26 반도체 소부장|제주반도체|17.9|11.6|메모리
2024~26 반도체 소부장|파두|14.9|8.2|SSD 컨트롤러
2024~26 반도체 소부장|피에스케이|14.8|10.7|반도체 장비
2024~26 반도체 소부장|삼현|13.0|8.5|로봇 부품
2024~26 반도체 소부장|원익IPS|9.1|6.3|반도체 장비
2024~26 지주·로봇·우주·원전|SK스퀘어|32.4|10.2|지주(하이닉스)
2024~26 지주·로봇·우주·원전|로보티즈|31.2|21.0|로봇
2024~26 지주·로봇·우주·원전|스피어|35.5|26.3|우주 소재
2024~26 지주·로봇·우주·원전|휴림로봇|24.8|18.6|로봇
2024~26 지주·로봇·우주·원전|우리기술|23.3|17.1|원전 제어
2024~26 지주·로봇·우주·원전|현대무벡스|20.9|14.6|물류 로봇
2024~26 지주·로봇·우주·원전|두산|20.6|5.7|지주
2024~26 지주·로봇·우주·원전|우리로|16.5|9.8|광통신·양자
2024~26 지주·로봇·우주·원전|비에이치아이|16.3|10.3|원전·발전설비
2024~26 지주·로봇·우주·원전|HJ중공업|15.8|12.2|조선·방산
2024~26 지주·로봇·우주·원전|에이비엘바이오|13.6|9.9|바이오
2024~26 지주·로봇·우주·원전|한화시스템|11.6|6.0|방산·우주
"""

# 리서치 1-3 (미장 대표)
US_REP = """
2009~11 금융위기 회복|SiriusXM|37.0|23.2|위성라디오
2009~11 금융위기 회복|Las Vegas Sands|40.2|22.2|카지노
2009~11 금융위기 회복|Lululemon|19.7|10.1|애슬레저
2009~11 금융위기 회복|Ford|12.7|7.6|자동차
2009~11 금융위기 회복|Netflix|7.8|5.1|스트리밍
2009~11 금융위기 회복|Booking|6.9|4.1|온라인 여행
2009~11 금융위기 회복|Chipotle|5.9|3.7|외식
2009~11 금융위기 회복|Salesforce|6.0|3.8|SaaS
2009~11 금융위기 회복|Apple|4.5|2.8|스마트폰
2009~11 금융위기 회복|Amazon|4.0|2.6|이커머스·클라우드
2010~14 바이오·SNS·전기차 1차|Tesla|10.9|7.8|전기차
2010~14 바이오·SNS·전기차 1차|Netflix|9.2|6.7|스트리밍
2010~14 바이오·SNS·전기차 1차|Monster|7.0|5.6|에너지음료
2010~14 바이오·SNS·전기차 1차|Regeneron|7.1|5.2|바이오
2010~14 바이오·SNS·전기차 1차|Micron|6.8|4.8|메모리
2010~14 바이오·SNS·전기차 1차|Meta|4.4|3.1|SNS
2010~14 바이오·SNS·전기차 1차|Broadcom|4.6|3.4|반도체
2010~14 바이오·SNS·전기차 1차|Palo Alto|5.0|4.3|사이버보안
2015~18 GPU·클라우드|Nvidia|10.2|6.7|GPU
2015~18 GPU·클라우드|AMD|9.7|8.1|CPU·GPU
2015~18 GPU·클라우드|Block|9.3|6.8|핀테크
2015~18 GPU·클라우드|Micron|6.8|5.1|메모리
2015~18 GPU·클라우드|Arista|5.7|4.2|데이터센터 네트워크
2015~18 GPU·클라우드|Exelixis|14.5|13.7|항암 바이오
2015~18 GPU·클라우드|Chemours|19.3|14.1|화학
2017~20 SaaS·의료기기|Tandem Diabetes|38.8|30.5|의료기기
2017~20 SaaS·의료기기|Arrowhead|24.5|20.8|RNAi 바이오
2017~20 SaaS·의료기기|Carvana|9.0|7.3|온라인 중고차
2017~20 SaaS·의료기기|DocuSign|8.3|6.1|SaaS
2017~20 SaaS·의료기기|Etsy|7.8|6.6|이커머스
2017~20 SaaS·의료기기|AMD|6.6|5.1|CPU·GPU
2017~20 SaaS·의료기기|Twilio|6.5|5.8|SaaS
2019~21 클린에너지·코로나|Enphase|45.4|30.4|태양광
2019~21 클린에너지·코로나|Moderna|39.9|25.6|mRNA 백신
2019~21 클린에너지·코로나|Tesla|25.4|18.1|전기차
2019~21 클린에너지·코로나|Bloom Energy|18.4|14.2|연료전지
2019~21 클린에너지·코로나|SolarEdge|11.1|7.5|태양광
2019~21 클린에너지·코로나|Celsius|34.2|17.4|에너지음료
2019~21 클린에너지·코로나|Penn|37.9|22.9|스포츠 베팅
2019~21 클린에너지·코로나|Crocs|21.9|11.2|신발
2019~21 클린에너지·코로나|Carvana|17.0|9.2|온라인 중고차
2019~21 클린에너지·코로나|CrowdStrike|9.3|5.1|사이버보안
2019~21 클린에너지·코로나|Nvidia|7.7|3.9|GPU
2020~22 원자재·에너지|Matador|52.1|29.7|셰일오일
2020~22 원자재·에너지|Antero|49.8|28.4|천연가스
2020~22 원자재·에너지|Peabody|41.6|33.6|석탄
2020~22 원자재·에너지|Permian Resources|39.6|23.4|셰일오일
2020~22 원자재·에너지|Ovintiv|25.3|14.4|셰일오일·가스
2020~22 원자재·에너지|Alcoa|19.1|9.4|알루미늄
2020~22 원자재·에너지|Devon|15.0|8.6|셰일오일
2020~22 원자재·에너지|Occidental|9.1|7.5|석유
2022~24 AI 1차·크립토|Carvana|75.6|49.7|온라인 중고차
2022~24 AI 1차·크립토|AppLovin|45.7|28.4|광고 테크
2022~24 AI 1차·크립토|Supermicro|36.0|31.6|AI 서버
2022~24 AI 1차·크립토|Palantir|17.4|11.0|AI 소프트웨어
2022~24 AI 1차·크립토|Nvidia|13.0|8.7|GPU
2022~24 AI 1차·크립토|Vertiv|14.1|10.2|데이터센터 전력·냉각
2022~24 AI 1차·크립토|Abercrombie|14.1|10.6|의류
2022~24 AI 1차·크립토|Coinbase|11.1|7.1|크립토
2022~24 AI 1차·크립토|e.l.f.|10.8|8.2|화장품
2022~24 AI 1차·크립토|Vistra|9.8|6.5|전력(원전)
2022~24 AI 1차·크립토|Meta|6.9|4.5|SNS·AI
2023~25 핀테크·원전·방산|Robinhood|19.5|13.0|핀테크
2023~25 핀테크·원전·방산|Powell Industries|15.2|10.0|전력장비
2023~25 핀테크·원전·방산|Hims & Hers|12.9|8.8|원격의료
2023~25 핀테크·원전·방산|Coeur Mining|11.8|7.9|은광
2023~25 핀테크·원전·방산|Talen Energy|8.9|5.6|원전 전력
2023~25 핀테크·원전·방산|Kratos|8.0|5.8|방산(드론)
2023~25 핀테크·원전·방산|Constellation Energy|5.0|3.3|원전 전력
2023~25 핀테크·원전·방산|Broadcom|4.8|3.2|AI 반도체
2024~26 메모리·광통신·전력|Sandisk|84.4|57.2|낸드
2024~26 메모리·광통신·전력|Bloom Energy|38.9|30.7|연료전지
2024~26 메모리·광통신·전력|Lumentum|28.4|19.9|광통신
2024~26 메모리·광통신·전력|Western Digital|27.9|18.8|스토리지
2024~26 메모리·광통신·전력|Micron|20.4|14.1|메모리
2024~26 메모리·광통신·전력|Seagate|18.4|13.4|HDD
2024~26 메모리·광통신·전력|Ciena|14.3|10.1|광통신
2024~26 메모리·광통신·전력|TTM Tech|14.2|9.6|PCB
2024~26 메모리·광통신·전력|Centrus|13.9|10.8|우라늄 농축
2024~26 메모리·광통신·전력|Argan|12.9|9.7|발전소 건설
2024~26 메모리·광통신·전력|Vicor|11.8|8.7|전력 반도체
2024~26 메모리·광통신·전력|Sterling|10.8|7.4|데이터센터 건설
2024~26 메모리·광통신·전력|MP Materials|10.0|7.8|희토류
2024~26 메모리·광통신·전력|GE Vernova|9.0|6.3|전력기기
2024~26 메모리·광통신·전력|Dell|9.2|6.1|AI 서버
2024~26 메모리·광통신·전력|AMD|8.6|5.5|CPU·GPU
2024~26 메모리·광통신·전력|Intel|8.1|5.4|반도체
"""


# leaders.csv 사이클 이름 → 리서치 1-1 표의 사이클 이름
KR_CYCLE = {
    "2009-11 차화정": "2009~11 차화정", "2012-16 바이오": "2012~16 바이오", "2013 모바일게임": "2013~14 모바일게임",
    "2014-15 중국소비": "2014~15 중국소비", "2015 제약": "2015 제약", "2016-18 반도체·바이오": "2016~19 반도체·바이오",
    "2017-19 바이오": "2016~19 반도체·바이오", "2020-21 BBIG": "2019~21 BBIG·코로나",
    "2020-23 2차전지": "2020~23 2차전지", "2022-23 2차전지": "2020~23 2차전지", "2023-24 AI반도체": "2023~24 AI반도체",
    "2022-26 전력": "2022~26 전력기기", "2022-26 방산": "2022~26 방산", "2023-26 K소비재": "2023~26 K소비재",
    "2023-26 바이오": "2023~26 바이오·로봇", "2023-26 로봇": "2023~26 바이오·로봇",
    "2023-26 원전": "2023~26 조선·원전", "2023-26 조선": "2023~26 조선·원전",
    "2025-26 증권": "2025~26 반도체·증권", "2025-26 반도체": "2025~26 반도체·증권",
}


def r1(x):
    """소수 1자리 반올림 (14.35 → 14.4)"""
    return float(f"{float(x) + 1e-9:.1f}")


def rd(path):
    return pd.read_csv(path, encoding="utf-8-sig")


def parse(block):
    out = []
    for line in block.strip().splitlines():
        cyc, name, mu, rel, theme = line.split("|")
        out.append({"cycle": cyc, "name": name, "mult": float(mu), "rel": float(rel), "theme": theme})
    return out


def find(df, it):
    """배수·지수대비(소수 1자리)로 찾고, 여러 개면 이름으로 좁힌다"""
    c = df[((df["mult"] - it["mult"]).abs() <= 0.06) & ((df["rel"] - it["rel"]).abs() <= 0.06)]
    if len(c) > 1:
        c = c[c["name"].str.contains(it["name"].split()[0], case=False, regex=False)]
    if len(c) != 1:
        raise SystemExit(f"매칭 실패: {it}")
    return c.iloc[0]


def yearly(px, sym):
    s = px[px["ticker"] == sym].set_index("Date")["Close"].sort_index()
    s.index = pd.to_datetime(s.index)
    out = {}
    last = s.groupby(s.index.year).last()
    for y in last.index[1:]:
        ys = s[s.index.year == y]
        ret = (last[y] / last[y - 1] - 1) * 100
        dd = ((ys / ys.cummax()) - 1).min() * 100
        reg = "상승" if ret >= UP else "하락" if ret <= DOWN else "횡보"
        out[int(y)] = {"ret": round(ret, 1), "mdd": round(dd, 1), "regime": reg,
                       "partial": bool(ys.index.max().month < 12 or ys.index.max().day < 20)}
    return out


def now_vs_peak(px, tk, trough, peak):
    s = px[px["ticker"] == tk].set_index("Date")["Close"].sort_index()
    if s.empty:
        return None
    w = s[(s.index >= trough) & (s.index <= peak)]
    if w.empty:
        return None
    return round(float(s.iloc[-1] / w.max() - 1), 3)


def code_of(tk):
    return tk.split(".")[0]


def row(m, tk, name, cycle, theme, r, rep, src, now):
    return {"m": m, "tk": tk, "code": code_of(tk) if m == "KR" else tk, "name": str(name).strip(),
            "cycle": cycle, "theme": theme, "trough": str(r["trough"])[:10], "peak": str(r["peak"])[:10],
            "months": r1(r["months"]), "mult": r1(r["mult"]),
            "rel": r1(r["rel"]), "now": now, "rep": rep, "src": src}


def main(src, out):
    p = lambda f: os.path.join(src, f)
    kpx, upx = pd.read_csv(p("leaders_px.csv.gz")), pd.read_csv(p("us_leaders_px.csv.gz"))
    years = {"KR": {"KOSPI": yearly(kpx, "^KS11"), "KOSDAQ": yearly(kpx, "^KQ11")},
             "US": {"SP500": yearly(upx, "^GSPC"), "NASDAQ": yearly(upx, "^IXIC")}}
    items, seen = [], set()

    def add(it):
        key = (it["tk"], it["trough"][:7])
        if key in seen:
            return
        seen.add(key)
        items.append(it)

    # 국장 1-1 수동 선정
    for _, r in rd(p("leaders.csv")).iterrows():
        if pd.isna(r["mult"]):              # 데이터 없음 (엘앤에프)
            continue
        cyc = KR_CYCLE.get(str(r["cycle"]), str(r["cycle"]).replace("-", "~"))
        add(row("KR", r["ticker"], r["name"], cyc, r["theme"], r, True, "1-1",
                round(float(r["now_vs_peak"]), 3) if pd.notna(r["now_vs_peak"]) else None))
    # 국장 1-2 / 미장 1-3 대표
    ks, us = rd(p("scan_leaders.csv")), rd(p("us_scan_leaders.csv"))
    for m, block, df, px in (("KR", KR_REP, ks, kpx), ("US", US_REP, us, upx)):
        for it in parse(block):
            r = find(df, it)
            add(row(m, r["ticker"], r["name"] if m == "KR" else it["name"], it["cycle"], it["theme"], r, True,
                    "1-2" if m == "KR" else "1-3", now_vs_peak(px, r["ticker"], r["trough"], r["peak"])))
    # 나머지 스캔 결과 (대표 아님)
    for m, f, px in (("KR", "leaders_set.csv", kpx), ("US", "us_leaders_set.csv", upx)):
        for _, r in rd(p(f)).iterrows():
            add(row(m, r["ticker"], r["name"], "", "", r, False, "scan",
                    now_vs_peak(px, r["ticker"], r["trough"], r["peak"])))

    asof = json.load(open(p("asof.json"))).get("last") if os.path.exists(p("asof.json")) else None
    data = {"asof": asof, "rule": {"up": UP, "down": DOWN}, "years": years, "leaders": items}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    kr = sum(1 for x in items if x["m"] == "KR")
    print(f"저장 {out} · 국장 {kr} · 미장 {len(items) - kr} · 대표 {sum(x['rep'] for x in items)}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "docs/data/past_leaders.json")
