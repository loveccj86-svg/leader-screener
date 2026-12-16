"""엔벨로프 10·10 결과 → 한 파일 HTML (데이터·lightweight-charts 내장). 사용: python idx_env10_gallery.py 템플릿css 본문html lwc.js 출력.html"""
import json, sys
from pathlib import Path
css, body, lwc, out = sys.argv[1:5]
d = json.load(open(Path(__file__).parent / "results_idx/env10.json"))
data = json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
head = """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>나스닥 엔벨로프 10·10 하단 반등 — 차트 모아보기</title>
<meta name="claude:search" content="나스닥 종합과 나스닥100 일봉이 엔벨로프(10일 이동평균 -10%) 하단선에 닿은 날(1990년 이후)을 신호로, 1·2·5·10·20·60일 최대 반등폭, 걸린 일수, +3%/+5%/+10% 도달 비율, 종료 수익, 최대낙폭, 시기별 결과와 실패 사례, 신호별 차트를 모은 백테스트.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
"""
extra = """<style>
.three{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:12px}
@media(max-width:900px){.three{grid-template-columns:1fr}}
.box{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:10px 14px}
.box h3{margin:0 0 6px;font-size:14px}.box ul{margin:0;padding-left:18px;font-size:13px;line-height:1.6;color:var(--ink2)}.box b{color:var(--ink)}
tr.base td{color:var(--ink3);font-size:12px}
.rlab{position:absolute;left:6px;bottom:6px;z-index:5;background:#f08c00;color:#fff;font-size:12px;padding:3px 8px;border-radius:6px}
</style>
</head>
"""
s = open(css).read()
html = head + s + extra + open(body).read().replace("__LWC__", open(lwc).read()).replace("__DATA__", data)
open(out, "w").write(html)
print(out, len(html))
