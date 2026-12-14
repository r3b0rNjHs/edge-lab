import json, urllib.request, time, os, sys
U='https://api.hyperliquid.xyz/info'
OUT=sys.argv[1] if len(sys.argv) > 1 else 'research/work/hl'
os.makedirs(OUT, exist_ok=True)
def post(b):
    for i in range(8):
        try:
            r=urllib.request.Request(U,data=json.dumps(b).encode(),headers={'content-type':'application/json'})
            return json.load(urllib.request.urlopen(r,timeout=30))
        except Exception as e:
            time.sleep(2**i)
    raise RuntimeError(b)
coins=[]
for dex in ['xyz','']:
    b={"type":"metaAndAssetCtxs"}
    if dex: b['dex']=dex
    meta,ctx=post(b)
    rows=[(u['name'],float(c.get('dayNtlVlm') or 0)) for u,c in zip(meta['universe'],ctx) if not u.get('isDelisted')]
    rows=[r for r in rows if r[1]>=5e5]
    rows.sort(key=lambda r:-r[1])
    coins+= [r[0] for r in rows[: (200 if dex else 20)]]
print(len(coins),flush=True)
start0=int(time.mktime((2025,7,1,0,0,0,0,0,0))*1000)
now=int(time.time()*1000)
for c in coins:
    fn=f"{OUT}/{c.replace(':','_')}.json"
    if os.path.exists(fn):
        d=json.load(open(fn))
        if 'daily' not in d:
            k=post({"type":"candleSnapshot","req":{"coin":c,"interval":"1d","startTime":start0,"endTime":now}})
            d['daily']=[(x['t'],float(x['o']),float(x['c']),float(x['v'])) for x in k]; json.dump(d,open(fn,'w'))
        continue
    fund=[]; t=start0
    while True:
        h=post({"type":"fundingHistory","coin":c,"startTime":t})
        if not h: break
        fund+=h
        if len(h)<500: break
        t=h[-1]['time']+1
        time.sleep(0.3)
    k=[]; t=start0
    while t<now:
        kk=post({"type":"candleSnapshot","req":{"coin":c,"interval":"1h","startTime":t,"endTime":now}})
        if not kk: break
        k+=kk
        if len(kk)<5000: break
        t=kk[-1]['t']+1
    kd=post({"type":"candleSnapshot","req":{"coin":c,"interval":"1d","startTime":start0,"endTime":now}})
    json.dump({'daily':[(x['t'],float(x['o']),float(x['c']),float(x['v'])) for x in kd],'funding':[(x['time'],float(x['fundingRate'])) for x in fund],'candles':[(x['t'],float(x['o']),float(x['c']),float(x['v'])) for x in k]},open(fn,'w'))
    print(c,len(fund),len(k),flush=True)
print('DONE')
