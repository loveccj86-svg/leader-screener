"""검증용 넓은 표본: 2015-06-15 이후 국내 신규상장(스팩·재상장 제외) 전부 중 상장 후 250거래일 안에 상장 후 최고가 대비 −50% 닿은 종목.
(핵심 47건 = 상장 직후 3일+ 연속 급등 +30%↑ 은 따로 표시)"""
import glob
import numpy as np
import pandas as pd
import lh_ladder2 as L

R = L.B / "results_b4"
meta = pd.read_csv(R / "meta.csv", dtype={"code": str})
meta = meta[(meta.first_date >= "2015-06-15") & ~meta.name.str.contains("스팩")]
meta = meta[~meta.name.isin({"효성화학", "두산퓨얼셀", "솔루스첨단소재", "SK이터닉스", "이지바이오"})]
px = pd.concat([pd.read_parquet(f, columns=["code", "date", "o", "h", "l", "c", "v"]) for f in sorted(glob.glob(str(R / "pxL_*.parquet")))])
px = px[px.code.isin(set(meta.code))].sort_values(["code", "date"])
M = meta.set_index("code")


def events():
    out = []
    for code, x in px.groupby("code", sort=False):
        x = x[(x.o > 0) & (x.v > 0) & (x.c > 0)]
        if len(x) < 30:
            continue
        d = x.date.dt.strftime("%Y-%m-%d").to_numpy(); o, h, l, c, v = (x[k].to_numpy(float) for k in "ohlcv")
        if d[0][:7] > str(M.loc[code].first_date)[:7]:  # 데이터 시작이 상장보다 늦으면 제외
            continue
        pk = h[0]; ipk = 0; hit = None
        for i in range(1, min(len(c), 250)):
            if l[i] <= pk * 0.5:
                hit = i; break
            if h[i] > pk:
                pk = h[i]; ipk = i
        if hit is None:
            continue
        run = 1 if c[0] > o[0] else 0
        if run:
            while run < len(c) and c[run] > c[run - 1]:
                run += 1
        surge = h[:max(run, 1)].max() / o[0] - 1
        core = run >= 3 and surge >= 0.3
        out.append(dict(key=f"{code}_{d[ipk]}", tk=code, name=M.loc[code]["name"], peak=pk, peak_d=d[ipk], i_pk=ipk, i0=hit + 1, e_d=d[hit],
                        core=core, S=dict(d=d, o=o, h=h, l=l, c=c, v=v)))
    return out


EV = events()
if __name__ == "__main__":
    print(len(EV), sum(e["core"] for e in EV))
