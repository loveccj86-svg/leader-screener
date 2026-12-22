"""현재 종목 테마를 받아올 수 있는 곳 확인 (일회용)"""
import json, re, requests
H={"User-Agent":"Mozilla/5.0"}
out={}
for u in ("https://m.stock.naver.com/api/stocks/theme?page=1&pageSize=100",
          "https://m.stock.naver.com/api/stocks/theme?page=3&pageSize=100",
          "https://finance.naver.com/sise/theme.naver?&page=1",
          "https://m.stock.naver.com/api/stocks/industry?page=1&pageSize=100"):
    try:
        r=requests.get(u,headers=H,timeout=20); r.encoding=r.apparent_encoding if "finance.naver" in u else "utf-8"
        out[u]=[r.status_code,len(r.content),r.text[:1500]]
        if "finance.naver" in u: out[u].append(re.findall(r'type=theme&no=(\d+)">([^<]+)',r.text)[:50])
        elif "theme" in u and r.ok:
            g=(r.json().get("groups") or [{}])[0].get("no")
            if g:
                x=f"https://m.stock.naver.com/api/stocks/theme/{g}?page=1&pageSize=100"; q=requests.get(x,headers=H,timeout=20); out[x]=[q.status_code,len(q.content),q.text[:2500]]
    except Exception as e: out[u]=repr(e)
x="https://finance.naver.com/sise/sise_group_detail.naver?type=theme&no=1"
r=requests.get(x,headers=H,timeout=20); r.encoding="euc-kr"; out[x]=[r.status_code,len(r.content),re.findall(r'code=(\d{6})">([^<]+)',r.text)[:40]]
json.dump(out,open("probe/theme_out.json","w"),ensure_ascii=False,indent=1)
