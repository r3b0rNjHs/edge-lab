import pandas as pd, glob, numpy as np
D='research/work/data/csv/'
out={}
for s in ['BTCUSDT','ETHUSDT','SOLUSDT']:
    df=pd.concat([pd.read_csv(f) for f in sorted(glob.glob(D+s+'*.csv'))])
    df['t']=pd.to_datetime(df.calc_time,unit='ms'); df=df.set_index('t').sort_index()
    out[s]=df.last_funding_rate
    print(s, df.index[0], df.index[-1], len(df), 'intervals', df.funding_interval_hours.unique())
print()
# annualized gross funding by year (sum of payments per year, scaled to full year)
for s,r in out.items():
    y=r.groupby(r.index.year).agg(['sum','count','mean'])
    y['ann%']=y['mean']*3*365*100
    y['neg%']=r.groupby(r.index.year).apply(lambda x:(x<0).mean()*100)
    print(s); print(y[['count','ann%','neg%']].round(2))
# last 12 months
for s,r in out.items():
    l=r[r.index>=r.index[-1]-pd.Timedelta(days=365)]
    print(s,'last12m ann%',round(l.mean()*1095*100,2),' last3m',round(r[r.index>=r.index[-1]-pd.Timedelta(days=90)].mean()*1095*100,2))
pd.to_pickle(out,'research/work/fund.pkl')
