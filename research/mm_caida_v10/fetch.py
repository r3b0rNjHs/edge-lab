import sqlite3, json, os, time, urllib.request, sys, threading
from concurrent.futures import ThreadPoolExecutor
D='/tmp/claude-0/s/497661298088/scratchpad/agente_b/cache'
c=sqlite3.connect('/tmp/claude-0/s/497661298088/scratchpad/bk2.sqlite')
rows=c.execute("select inst,entry_ts from round_trips where strategy like 'market_maker%' and strategy not in ('market_maker_v10_kr','market_maker_v10_xp')").fetchall()
need={}
for inst,t in rows:
    need.setdefault(inst,[]).append((int(t//60)*60-24*3600-120, int(t//60)*60+66*60))
T0=1797552000-3*86400  # approx 12-13
T1=1798005600
for b in ['BTC-USDT-SWAP','ETH-USDT-SWAP','SOL-USDT-SWAP','XRP-USDT-SWAP','DOGE-USDT-SWAP','SUI-USDT-SWAP','BNB-USDT-SWAP','HYPE-USDT-SWAP']:
    need.setdefault(b,[]).append((1797120000,T1))  # desde 12-13 00:00
def merge(iv):
    iv.sort(); out=[]
    for a,b in iv:
        if out and a<=out[-1][1]: out[-1][1]=max(out[-1][1],b)
        else: out.append([a,b])
    return out
def get(url):
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'curl/8.5.0'}),timeout=20) as r: return json.loads(r.read())
        except Exception as e: time.sleep(1+k)
    return None
def work(inst):
    fn=f'{D}/{inst}.json'
    data={}
    if os.path.exists(fn): data=json.load(open(fn))
    nreq=0
    for a,b in merge(need[inst]):
        after=(b+60)*1000
        while True:
            # skip if cached contiguous
            if str(after//1000-60) in data and str(a) in data: break
            j=get(f'https://www.okx.com/api/v5/market/history-candles?instId={inst}&bar=1m&limit=100&after={after}')
            nreq+=1; time.sleep(0.15)
            if not j or j.get('code')!='0' or not j['data']: break
            for r in j['data']: data[str(int(r[0])//1000)]=[float(r[1]),float(r[2]),float(r[3]),float(r[4]),float(r[7]) if len(r)>7 and r[7] else float(r[5])]
            last=int(j['data'][-1][0])
            if last//1000<=a: break
            after=last
    json.dump(data,open(fn,'w'))
    print(inst,len(data),nreq,flush=True)
insts=sorted(need,key=lambda i:-len(need[i]))
with ThreadPoolExecutor(3) as ex: list(ex.map(work,insts))
print('FIN')
