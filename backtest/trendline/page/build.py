import pickle,pandas as pd,sys,os; from pack import *
how={'Open':'first','High':'max','Low':'min','Close':'last'}
px=pickle.load(open('../w/px.pkl','rb')); K=pd.read_pickle('kr.pkl').sort_values('mc',ascending=False); K['mcs']=K.mc; K['mk']=K.mk.map(lambda m:'코스피' if m=='KOSPI' else '코스닥')
def gk(c): d=px[c]['d']; return d[d.index>='2021-01-01'],px[c]['w'],d.resample('ME').agg(how).dropna()
A=b64(pack(K,gk,'kr','2026-12-22')); B=None
UK='국내 대상은 시가총액 5,000억 원 이상, 최근 20일 평균 거래대금 10억 원 이상, 주가 기록 8년 이상인 보통주입니다.'; SK='국내 시세는 KRX 일별 시세 공개 저장소(1996년부터)입니다.'
if os.path.exists('us.pkl'):
    U=pd.read_pickle('us.pkl').sort_values('mc',ascending=False); U['mcs']=U.mc; r=lambda f:{k:g.set_index('d') for k,g in pd.read_parquet(f)[lambda x:x.t.isin(U.code)].groupby('t',observed=True)}
    d,w,m=r('../us/d.parquet'),r('../us/w.parquet'),r('../us/m.parquet'); w={k:v[v.index>='1990-01-01'] for k,v in w.items()}; m={k:v[v.index>='1990-01-01'] for k,v in m.items()}
    B=b64(pack(U,lambda c:(d[c],w[c],m[c]),'us','2026-12-22'))
UU='미국 대상은 시가총액 100억 달러 이상이거나 S&amp;P 500에 든 종목 중 최근 20주 평균 거래대금이 하루 1,000만 달러 이상, 주가 기록 8년 이상인 종목입니다.'; SU='미국 시세는 야후 파이낸스(1990년부터)입니다.'
lwc=open('/home/user/lw/package/dist/lightweight-charts.standalone.production.js').read().replace('</script','<\\/script'); T=open('tpl.html').read()
def out(f,t,ds,u,s): h=T.replace('__TITLE__',t).replace('__UNI__',u).replace('__SRC__',s).replace('__LWC__',lwc).replace('__DATA__',','.join(f'"{x}"' for x in ds)); open(f,'w').write(h); print(f,round(len(h.encode())/1e6,2),'MB')
out('kr.html','장기 추세선 하단 국내 종목',[A],UK,SK)
if B: out('us.html','장기 추세선 하단 미국 종목',[B],UU,SU); out('all.html','장기 추세선 하단 종목 (국내·미국)',[A,B],UK+' '+UU,SK+' '+SU)
