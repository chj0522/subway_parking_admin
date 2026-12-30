import os
for k in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[k]='1'
from pathlib import Path
import pandas as pd,numpy as np,joblib,json
import engine
from lightgbm import LGBMRegressor
from sklearn.ensemble import RandomForestRegressor,ExtraTreesRegressor
from sklearn.metrics import r2_score
root=Path(__file__).resolve().parent
def save(z,f):z.to_csv(f,index=False,encoding='utf-8-sig')
def score(y,v):
    y=np.asarray(y);v=np.asarray(v)
    assert len(y) and np.isfinite(v).all() and np.isfinite(y).all()
    e=v-y
    return [len(y),int((abs(e)*10<=y).sum()),100*(abs(e)*10<=y).mean(),abs(e).mean(),np.sqrt((e**2).mean()),r2_score(y,v) if len(y)>1 else np.nan,100*(10*e>y).mean(),100*(-10*e>y).mean(),int(((v==0)&(y==0)).sum())]
cols=['건수','충족건','충족률','MAE','RMSE','R2','과대율','과소율','양쪽0']
def features(x,event=False):
    m=engine.features(x)
    if event:
        m[79]=x.수송일.eq('2026-09-05').astype(int).values
    return m
def run(t,v,line,dr,group):
    out={};models={}
    raw=features(t); test=features(v)
    y=t.정답.to_numpy()
    def add(n,m,train=raw,val=test,log=False,w=None):
        target=np.log1p(y) if log else y
        m.fit(train,target,**({'sample_weight':w} if w is not None else {}))
        pred=m.predict(val)
        out[n]=np.maximum(0,np.expm1(pred) if log else pred)
        models[n]=m
    for n in ['Ridge','AutoReg','Naive','RF','ET','XGB']+(['Ridge+03','AutoReg+03'] if line=='9' else []):
        m=engine.fit(t,n);out[n]=engine.predict(m,v);models[n]=m
    def lgb(**options):
        return LGBMRegressor(n_estimators=90,num_leaves=24,learning_rate=.085,min_child_samples=9,random_state=42,n_jobs=1,verbosity=-1,**options)
    add('LGB',lgb())
    add('LogLGB',lgb(),log=True)
    add('LogRF',RandomForestRegressor(n_estimators=60,random_state=42,n_jobs=1),log=True)
    add('LogET',ExtraTreesRegressor(n_estimators=60,random_state=42,n_jobs=1),log=True)
    for power in [.5,1,1.5]:
        w=np.maximum(y,10.)**(-power)
        add(f'W{power}',lgb(),w=w/w.mean())
    for q in range(30,71,5):add('Q'+str(q),lgb(objective='quantile',alpha=q/100))
    if line!='신':
        add('EventRF',RandomForestRegressor(n_estimators=60,random_state=42,n_jobs=1),features(t,True),features(v,True))
    return pd.DataFrame(out,index=v.index),models
def worker(arg):
    st,dr,group=arg
    d=root/st
    a=pd.read_csv(d/'data.csv',parse_dates=['일시','수송일']).set_index('일시')
    a=a[(a.방향==dr)&(a.유형==group)].sort_index()
    train=a[a.분할=='train'];test=a[a.분할=='test']
    dates=['2025-01-01','2025-04-01','2025-07-01','2025-10-01','2026-01-01'] if st.startswith('5') else ['2026-06-01','2026-07-15','2026-09-01','2026-10-12','2026-11-27']
    vs=[]
    for i,(lo,hi) in enumerate(zip(dates,dates[1:]),1):
        t=train[train.수송일<lo];v=train[(train.수송일>=lo)&(train.수송일<hi)]
        if not len(v):continue
        assert t.수송일.max()<v.수송일.min()
        z,_=run(t,v,st[0],dr,group)
        z['fold']=i;vs.append(z)
    o=pd.concat(vs)
    if test.empty:test=train.tail(1)
    b,models=run(train,test,st[0],dr,group)
    if not (a.분할=='test').any():b=b.iloc[:0]
    name=group+dr
    joblib.dump((o,b,models),d/(name+'.cache'),compress=1)
    print(st,name,len(o),len(b),flush=True)
