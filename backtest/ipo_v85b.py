"""수직 낙하 −85% 단타 다듬기 (상장폐지 포함 marcap 표본). ipo_mc_events.py 먼저."""
import pickle, numpy as np, pandas as pd
ev = pickle.load(open("/home/user/w/ipo_mc_ev.pkl", "rb"))
COST = 0.0023
def touches(th):
    out = []
    for e in ev:
        S = e["S"]; h, l, o = S["h"], S["l"], S["o"]; n = len(h); P = e["peak"] * (1 - th)
        for i in range(e["i_pk"] + 1, n):
            if h[i] > e["peak"]: break
            if l[i] <= P: out.append((e, i, P)); break
    return out
if __name__ == "__main__":
    import ipo_broad as BR
    old = {(e["tk"]) for e in BR.EV}
    T = touches(0.85)
    df = pd.DataFrame([dict(tk=e["tk"], name=e["name"], vert=e["vert"], delist=e["delist"], d=e["S"]["d"][j], ld=e["list_d"], last=e["last_d"]) for e, j, P in T])
    print("−85% 전체", len(df), "수직", df.vert.sum(), "수직 상폐", (df.vert & df.delist).sum(), "비수직 상폐", (~df.vert & df.delist).sum())
    v = df[df.vert]; print(v.groupby(v.d.str[:4]).size().to_dict())
    print("2015-06 이후 수직", (v.ld >= "2015-06-15").sum(), "옛 표본에 있음", v.tk.isin(old).sum())
    print(v[v.delist].to_string())
