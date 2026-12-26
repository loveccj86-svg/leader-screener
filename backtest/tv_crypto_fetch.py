# 트레이딩뷰 올인원 지표 검증용: 비트코인·이더리움 4시간봉(바이낸스 공개 자료) + 미국 ETF 일봉 수집
import io, zipfile, time, requests, pandas as pd, yfinance as yf
OUT = 'backtest/results_tv/'
C = ['t', 'o', 'h', 'l', 'c', 'v']
R = []
now = pd.Timestamp.now(tz='UTC').tz_localize(None)
def get(url):
    for k in range(3):
        try:
            r = requests.get(url, timeout=30)
            if r.status_code == 404: return None
            r.raise_for_status()
            d = pd.read_csv(io.BytesIO(zipfile.ZipFile(io.BytesIO(r.content)).read(zipfile.ZipFile(io.BytesIO(r.content)).namelist()[0])), header=None).iloc[:, :6]
            d.columns = C
            d = d[pd.to_numeric(d.t, errors='coerce').notna()].astype(float)
            d['t'] = d.t.where(d.t < 1e14, d.t / 1000)  # 2025년부터 마이크로초
            return d
        except Exception as e:
            print('재시도', url, e); time.sleep(3)
for s in ('BTCUSDT', 'ETHUSDT'):
    for m in pd.period_range('2017-08', now.to_period('M'), freq='M'):
        d = get(f'https://data.binance.vision/data/spot/monthly/klines/{s}/4h/{s}-4h-{m}.zip')
        if d is None:
            for x in pd.date_range(m.start_time, min(m.end_time, now), freq='D'):
                e = get(f'https://data.binance.vision/data/spot/daily/klines/{s}/4h/{s}-4h-{x.date()}.zip')
                if e is not None: R.append(e.assign(tk=s))
        else: R.append(d.assign(tk=s))
d = pd.concat(R).drop_duplicates(['tk', 't']).sort_values(['tk', 't'])
d['t'] = pd.to_datetime(d.t, unit='ms')
d.to_parquet(OUT + 'crypto_4h.parquet')
print(d.groupby('tk').t.agg(['min', 'max', 'size']))
E = []
for s in ('QQQ', 'SPY', 'SOXX', 'BTC-USD', 'ETH-USD'):
    x = yf.Ticker(s).history(period='max', auto_adjust=True).reset_index()
    x['Date'] = pd.to_datetime(x.Date).dt.tz_localize(None).dt.normalize()
    x = x.rename(columns=dict(Date='t', Open='o', High='h', Low='l', Close='c', Volume='v'))[C].assign(tk=s)
    E.append(x)
d = pd.concat(E); d.to_parquet(OUT + 'etf_d.parquet')
print(d.groupby('tk').t.agg(['min', 'max', 'size']))
