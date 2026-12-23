import json,time,urllib.request,sqlite3,os
c=sqlite3.connect('/tmp/claude-0/s/497661298088/scratchpad/bk2.sqlite')
insts=[r[0] for r in c.execute("select distinct inst from round_trips where strategy like 'market_maker%' and inst like '%-SWAP'")]
out={}
for i in insts:
    rows=[];after=''
    for k in range(6):
        u=f'https://www.okx.com/api/v5/public/funding-rate-history?instId={i}&limit=100'+(f'&after={after}' if after else '')
        try: j=json.loads(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'curl/8.5.0'}),timeout=20).read())
        except Exception as e: print(i,e); break
        time.sleep(0.25)
        if not j.get('data'): break
        rows+= [(int(r['fundingTime'])//1000,float(r['realizedRate'] or r['fundingRate'])) for r in j['data']]
        after=j['data'][-1]['fundingTime']
        if int(after)//1000<1797100000: break
    out[i]=sorted(rows); print(i,len(rows),flush=True)
json.dump(out,open('/tmp/claude-0/s/497661298088/scratchpad/agente_b/funding.json','w'))
