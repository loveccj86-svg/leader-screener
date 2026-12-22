"""현재 종목의 테마 묶음 — 국장은 네이버 테마, 미장은 업종(yfinance industry)

국장: m.stock.naver.com 테마 목록 → 테마마다 구성 종목·시가총액. 매일 다시 받고, 실패하면 data/themes_kr.json 캐시를 쓴다.
미장: 재무 캐시(data/fundamentals.json)의 industry 로 묶고 한글 이름을 붙인다.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from .common import DATA, read_json, write_json

CACHE = DATA / "themes_kr.json"
API = "https://m.stock.naver.com/api/stocks/theme"
UA = {"User-Agent": "Mozilla/5.0"}

# 같은 회사의 두 번째 주식(의결권만 다름). 시가총액이 회사 전체 값이라 둘 다 세면 등수가 겹친다
SECOND_CLASS = {"GOOG": "GOOGL", "FOX": "FOXA", "NWS": "NWSA"}

IND_KO = {
    "Utilities - Regulated Electric": "전력", "Utilities - Regulated Gas": "가스", "Utilities - Diversified": "종합 유틸리티",
    "Utilities - Independent Power Producers": "독립 발전", "Utilities - Renewable": "신재생 발전", "Utilities - Regulated Water": "수도",
    "Software - Infrastructure": "소프트웨어(인프라)", "Software - Application": "소프트웨어(앱)", "Semiconductors": "반도체",
    "Semiconductor Equipment & Materials": "반도체 장비", "Specialty Industrial Machinery": "산업 기계", "Aerospace & Defense": "우주·방산",
    "Asset Management": "자산운용", "Diagnostics & Research": "진단·연구", "Medical Devices": "의료기기", "Medical Instruments & Supplies": "의료용품",
    "Drug Manufacturers - General": "대형 제약", "Drug Manufacturers - Specialty & Generic": "전문·복제약", "Biotechnology": "바이오",
    "Entertainment": "엔터·스트리밍", "Oil & Gas E&P": "석유·가스 생산", "Oil & Gas Midstream": "석유·가스 수송", "Oil & Gas Integrated": "종합 석유",
    "Oil & Gas Refining & Marketing": "정유", "Oil & Gas Equipment & Services": "석유 장비", "Specialty Chemicals": "특수 화학", "Chemicals": "화학",
    "Agricultural Inputs": "비료·농자재", "Information Technology Services": "IT 서비스", "Financial Data & Stock Exchanges": "거래소·금융 데이터",
    "Banks - Regional": "지역 은행", "Banks - Diversified": "대형 은행", "Capital Markets": "증권·투자은행", "Credit Services": "카드·결제",
    "Computer Hardware": "컴퓨터 하드웨어", "Consumer Electronics": "가전·전자", "Electronic Components": "전자부품", "Scientific & Technical Instruments": "계측기",
    "Communication Equipment": "통신장비", "Telecom Services": "통신", "Internet Content & Information": "인터넷 플랫폼", "Internet Retail": "온라인 쇼핑",
    "Electronic Gaming & Multimedia": "게임", "Insurance - Property & Casualty": "손해보험", "Insurance - Life": "생명보험", "Insurance - Diversified": "종합 보험",
    "Insurance Brokers": "보험 중개", "Insurance - Reinsurance": "재보험", "REIT - Specialty": "특수 리츠", "REIT - Residential": "주거 리츠", "REIT - Retail": "상업 리츠",
    "REIT - Industrial": "물류 리츠", "REIT - Healthcare Facilities": "의료 리츠", "REIT - Office": "오피스 리츠", "REIT - Hotel & Motel": "호텔 리츠",
    "Restaurants": "외식", "Lodging": "호텔", "Resorts & Casinos": "카지노·리조트", "Travel Services": "여행", "Airlines": "항공", "Railroads": "철도",
    "Trucking": "트럭 운송", "Integrated Freight & Logistics": "물류", "Auto Manufacturers": "완성차", "Auto Parts": "자동차 부품",
    "Auto & Truck Dealerships": "자동차 판매", "Farm & Heavy Construction Machinery": "중장비", "Electrical Equipment & Parts": "전력기기",
    "Engineering & Construction": "건설·엔지니어링", "Building Products & Equipment": "건축 자재", "Building Materials": "시멘트·골재", "Residential Construction": "주택 건설",
    "Packaged Foods": "가공식품", "Beverages - Non-Alcoholic": "음료", "Beverages - Brewers": "맥주", "Beverages - Wineries & Distilleries": "주류", "Confectioners": "제과",
    "Farm Products": "농축산", "Tobacco": "담배", "Household & Personal Products": "생활용품·화장품", "Discount Stores": "할인점", "Grocery Stores": "식료품점",
    "Specialty Retail": "전문 소매", "Home Improvement Retail": "인테리어 소매", "Apparel Retail": "의류 소매", "Apparel Manufacturing": "의류", "Footwear & Accessories": "신발·잡화",
    "Healthcare Plans": "건강보험", "Medical Care Facilities": "병원", "Medical Distribution": "의약품 유통", "Health Information Services": "의료 정보",
    "Gold": "금", "Copper": "구리", "Steel": "철강", "Aluminum": "알루미늄", "Other Industrial Metals & Mining": "기타 광산", "Solar": "태양광", "Uranium": "우라늄",
    "Packaging & Containers": "포장재", "Waste Management": "폐기물", "Consulting Services": "컨설팅", "Specialty Business Services": "기업 서비스",
    "Staffing & Employment Services": "인력 서비스", "Security & Protection Services": "보안", "Rental & Leasing Services": "렌탈", "Industrial Distribution": "산업재 유통",
    "Tools & Accessories": "공구", "Conglomerates": "복합 기업", "Advertising Agencies": "광고", "Broadcasting": "방송", "Publishing": "출판",
    "Real Estate Services": "부동산 서비스", "Electronics & Computer Distribution": "전자 유통", "Food Distribution": "식자재 유통", "Leisure": "레저",
}


def fetch_kr():
    """네이버 테마 → {"asof", "themes": {테마: [코드]}, "names": {코드: 이름}, "suf": {코드: .KS/.KQ}, "cap": {코드: 원}}"""
    import requests

    def get(url, page):
        r = requests.get(url, params={"page": page, "pageSize": 100}, headers=UA, timeout=15)
        r.raise_for_status()
        return r.json()

    groups, page = [], 1
    while page <= 10:
        g = get(API, page).get("groups") or []
        groups += g
        if len(g) < 100:
            break
        page += 1

    def members(g):
        rows, p = [], 1
        while p <= 5:
            part = get(f"{API}/{g['no']}", p).get("stocks") or []
            rows += part
            if len(part) < 100:
                break
            p += 1
        return g["name"], rows

    out = {"asof": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "themes": {}, "names": {}, "suf": {}, "cap": {}}
    with ThreadPoolExecutor(6) as ex:
        for name, rows in ex.map(members, groups):
            codes = []
            for r in rows:
                code = str(r.get("itemCode") or "")
                suf = {"KS": ".KS", "KQ": ".KQ"}.get((r.get("stockExchangeType") or {}).get("code"))
                if r.get("stockEndType") != "stock" or len(code) != 6 or code[-1] != "0" or not suf:   # 끝자리 0 = 보통주
                    continue
                codes.append(code)
                out["names"][code], out["suf"][code] = r.get("stockName"), suf
                try:
                    out["cap"][code] = float(r["marketValueRaw"])
                except (KeyError, TypeError, ValueError):
                    pass
            out["themes"][name] = codes
    if len(out["themes"]) < 50:
        raise ValueError(f"네이버 테마 {len(out['themes'])}개뿐")
    return out


def load_kr():
    try:
        d = fetch_kr()
        write_json(CACHE, d)
        return d
    except Exception as e:  # noqa: BLE001  테마를 못 받아도 목록은 나와야 함
        d = read_json(CACHE, {})
        print(f"  네이버 테마 실패 — 캐시({d.get('asof', '없음')}) 사용: {e}")
        return d


def groups_kr(d):
    suf = d.get("suf") or {}
    return {t: [c + suf[c] for c in cs if c in suf] for t, cs in (d.get("themes") or {}).items()}


def groups_us(syms, fcache):
    g = defaultdict(list)
    for s in syms:
        ind = str((fcache.get(s) or {}).get("industry") or "").replace("—", " - ").replace("  ", " ")
        if ind and s not in SECOND_CLASS:
            g[IND_KO.get(ind, ind)].append(s)
    return dict(g)


def rank_groups(groups, met, min_n, top=3):
    """테마 안 등수. met: {종목: {"ret": 1년 상승률, "cap": 시총, "amt": 평균 거래대금}}
    반환 {종목: [[테마, 종목 수, 상승률 등수, 시총 등수, 거래대금 등수], ...]} — 셋 중 하나라도 top 안인 테마만, 등수 밖은 None"""
    out = defaultdict(list)
    for t, syms in groups.items():
        syms = [s for s in dict.fromkeys(syms) if s in met]
        if len(syms) < min_n:
            continue
        rk = {}
        for i, k in enumerate(("ret", "cap", "amt")):
            order = sorted((s for s in syms if met[s].get(k) is not None), key=lambda s: -met[s][k])
            for n, s in enumerate(order[:top], 1):
                rk.setdefault(s, [None] * 3)[i] = n
        for s, r in rk.items():
            out[s].append([t, len(syms), *r])
    for s in out:      # 등수가 좋은 테마부터
        out[s].sort(key=lambda x: (sum(v or 9 for v in x[2:]), -x[1]))
    return dict(out)
