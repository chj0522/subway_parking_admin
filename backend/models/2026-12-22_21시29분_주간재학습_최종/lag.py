import os
for name in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[name]='1'
import pandas as pd,numpy as np
from lightgbm import LGBMRegressor
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.metrics import r2_score
import joblib,holidays
from concurrent.futures import ProcessPoolExecutor
kr=holidays.KR(years=range(2022,2028))
def features(history,index,mode):
    day=index.normalize()
    x=pd.DataFrame(index=index)
    x['hour']=index.hour;x['weekday']=day.weekday;x['month']=day.month;x['day']=day.day
    x['holiday']=day.isin(pd.to_datetime(list(kr))).astype(int)
    x['off']=((day.weekday>=5)|(x.holiday==1)).astype(int)
    x['year']=day.year
    if mode=='달력':return x
    def lag(n):return history.reindex(index-pd.Timedelta(days=n)).to_numpy()
    for n in [7,14,21,28]:x[f'lag_{n}']=lag(n)
    if mode=='D3':x['lag_3']=lag(3)
    k=3 if mode=='D3' else 7
    recent=pd.DataFrame({n:lag(n) for n in range(k,k+7)},index=index)
    x['rolling_mean_7']=recent.mean(axis=1)
    w=x[['lag_7','lag_14','lag_21','lag_28']]
    x['rolling_median_4w']=w.median(axis=1)
    x['weekly_mean']=w.mean(axis=1)
    x['trend_ratio']=(w.iloc[:,:2].mean(axis=1)+1)/(w.iloc[:,2:].mean(axis=1)+1)
    x['weeks']=w.count(axis=1)
    x['days']=recent.count(axis=1)
    return x
def learn(x,y):
    result={}
    for key in ['L40','L50','L60','Log','ET']:
        args=dict(n_estimators=85,learning_rate=.09,num_leaves=26,min_child_samples=10,n_jobs=1,random_state=42,verbosity=-1)
        if key=='ET':m=ExtraTreesRegressor(n_estimators=55,min_samples_leaf=2,n_jobs=1,random_state=42)
        elif key=='Log':m=LGBMRegressor(**args)
        else:m=LGBMRegressor(**args,objective='quantile',alpha=int(key[1:])/100)
        result[key]=m.fit(x.fillna(-1),np.log1p(y))
    return result
def outputs(models,x):
    v=pd.DataFrame({k:np.maximum(0,np.expm1(m.predict(x.fillna(-1)))) for k,m in models.items()},index=x.index)
    v['혼합']=v[['ET','L50','Log']].median(axis=1)
    if 'weeks' in x:
        v['최근혼합']=.5*v.혼합+.5*x.rolling_median_4w.fillna(v.혼합)
    return v
