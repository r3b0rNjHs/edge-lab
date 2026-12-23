import httpx, io, zipfile, pandas as pd, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
C=Path('/tmp/claude-0/s/497661298088/scratchpad/agente_d/cache')
BV="https://data.binance.vision/data/futures/um/daily/metrics"
E=pd.read_csv('/tmp/claude-0/s/497661298088/scratchpad/agente_d/entradas.csv')
coins=sorted(E.coin.unique())
days=pd.date_range('2026-12-06','2026-12-23',freq='D')
http=httpx.Client(timeout=60,limits=httpx.Limits(max_connections=32))
def get(sym,day):
    f=C/f"{sym}_{day:%Y-%m-%d}.csv"; miss=C/f"{sym}_{day:%Y-%m-%d}.none"
    if f.exists(): return True
    if miss.exists(): return False
    for i in range(4):
        try:
            r=http.get(f"{BV}/{sym}/{sym}-metrics-{day:%Y-%m-%d}.zip")
            if r.status_code==200:
                z=zipfile.ZipFile(io.BytesIO(r.content)); f.write_bytes(z.read(z.namelist()[0])); return True
            if r.status_code==404: miss.write_text(''); return False
        except Exception as e: err=e
    return False
def probe(coin):
    for sym in (f"{coin}USDT",f"1000{coin}USDT",f"1000000{coin}USDT"):
        if get(sym,pd.Timestamp('2026-12-20')) or get(sym,pd.Timestamp('2026-12-15')): return coin,sym
    return coin,None
with ThreadPoolExecutor(32) as ex: m=dict(ex.map(probe,coins))
ok={c:s for c,s in m.items() if s}
print(len(ok),'de',len(coins),'en Binance; sin:',[c for c in coins if c not in ok])
with ThreadPoolExecutor(32) as ex: res=list(ex.map(lambda a:get(*a),[(s,d) for s in ok.values() for d in days]))
print(sum(res),'archivos')
pd.Series(ok).to_csv('/tmp/claude-0/s/497661298088/scratchpad/agente_d/symmap.csv')
