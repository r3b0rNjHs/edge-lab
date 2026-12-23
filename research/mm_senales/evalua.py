import pandas as pd, numpy as np, sys
from sklearn.metrics import roc_auc_score
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
D='/tmp/claude-0/s/497661298088/scratchpad/agente_d/'
X=pd.read_csv(D+'feat.csv')
sub=sys.argv[1] if len(sys.argv)>1 else 'todas'
if sub=='okx': X=X[X.venue=='okx_swap'].reset_index(drop=True)
SPLIT=pd.Timestamp('2026-12-19 12:00',tz='UTC').timestamp()
X['h']=np.where(X.ts<SPLIT,1,2)
X['nops']=X.n
cont=['oi_1h','oi_6h','oi_1h_lado','oi_6h_lado','taker5_contra','taker30_contra','taker5_abs','cuentas_vs7d','cuentas_vs7d_lado',
 'grandes_pos_vs7d','grandes_pos_vs7d_lado','grandes_cuentas_vs7d','grandes_cuentas_vs7d_lado','oi_vs7d']
binv=['ev_otra_estrategia_msg','ev_funding_extremo','ev_pausa_vigilante','ev_otra_estrategia_op','ev_corea_cambio','ev_bithumb_aviso','ev_desbloqueo_Dm7_Dp2','ev_cualquiera','propia_toxica_1h']
def auc(y,s):
    return roc_auc_score(y,s) if y.nunique()==2 else np.nan
def evaluate(name,mark_fn,score):
    out={'var':name}
    for h in (1,2):
        d=X[X.h==h]; ok=score[d.index].notna()
        y=d.tox[ok]; s=score[d.index][ok]
        out[f'auc{h}']=auc(y,s); out[f'tox{h}']=int(y.sum()); out[f'ndat{h}']=int(ok.sum())
        m=mark_fn(d).fillna(False).astype(bool)
        base=d.usd.sum(); kept=d.usd[~m].sum()
        out[f'pct_ops{h}']=d.nops[m].sum()/d.nops.sum()
        out[f'mejora{h}']=kept-base   # $ ganados al quitar
        out[f'usd_marc{h}']=d.usd[m].sum(); out[f'tox_marc{h}']=f"{int(d.tox[m].sum())}/{int(m.sum())}"
    out['pasa']=bool(out['auc1']>=.62 and out['auc2']>=.62 and out['tox1']>=15 and out['tox2']>=15 and out['mejora1']>0 and out['mejora2']>0 and out['pct_ops1']<.4 and out['pct_ops2']<.4)
    return out
R=[]
h1=X[X.h==1]
for v in cont:
    a1=auc(h1.tox[h1[v].notna()],h1[v].dropna())
    sgn=1 if a1>=.5 else -1
    sc=sgn*X[v]
    thr=np.nanquantile(sc[h1.index],0.8)
    R.append(evaluate(f"{v} ({'+' if sgn>0 else '−'})",lambda d,sc=sc,thr=thr:sc[d.index]>=thr,sc))
for v in binv:
    R.append(evaluate(v,lambda d,v=v:d[v]==1,X[v].astype(float)))
# combinación: logística, cruzada
feats=cont+binv
def comb(train,test):
    d=X[X.h==train].dropna(subset=cont); t=X[X.h==test]
    mdl=make_pipeline(StandardScaler(),LogisticRegression(C=0.3,max_iter=2000)).fit(d[feats],d.tox)
    ptr=mdl.predict_proba(d[feats])[:,1]; thr=np.quantile(ptr,0.8)
    s=pd.Series(np.nan,index=X.index); tt=t.dropna(subset=cont)
    s[tt.index]=mdl.predict_proba(tt[feats])[:,1]
    return s,thr
s2,t2=comb(1,2); s1,t1=comb(2,1)
sc=s1.combine_first(s2); thrs={1:t1,2:t2}
R.append(evaluate('COMBINACIÓN logística (fuera de muestra)',lambda d:sc[d.index]>=thrs[int(d.h.iloc[0])],sc))
# solo sucesos, sin binance (cubre todas)
def comb2(train,test):
    d=X[X.h==train]; t=X[X.h==test]
    mdl=LogisticRegression(C=0.3,max_iter=2000).fit(d[binv],d.tox)
    thr=np.quantile(mdl.predict_proba(d[binv])[:,1],0.8)
    return pd.Series(mdl.predict_proba(t[binv])[:,1],index=t.index),thr
a,ta=comb2(2,1); b,tb=comb2(1,2); sc2=pd.concat([a,b]); th2={1:ta,2:tb}
R.append(evaluate('COMBINACIÓN solo sucesos (fuera de muestra)',lambda d:sc2[d.index]>=th2[int(d.h.iloc[0])],sc2))
R=pd.DataFrame(R)
pd.set_option('display.width',250)
print(sub, 'entradas',len(X),'tóxicas',int(X.tox.sum()),'por mitad',X.groupby('h').agg(n=('tox','size'),tox=('tox','sum'),usd=('usd','sum'),ops=('nops','sum')).to_dict())
print(R.round(3).to_string())
R.to_csv(D+f'resultado_{sub}.csv',index=False)
