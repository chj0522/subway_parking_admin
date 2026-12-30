from pathlib import Path
import numpy as np,pandas as pd,holidays,joblib
from variants import HourRidge,HourAutoReg
from regression import WeeklyNaive
from sklearn.ensemble import ExtraTreesRegressor,RandomForestRegressor
from xgboost import XGBRegressor
root=Path(__file__).resolve().parent
kr=holidays.KR(years=range(2022,2028))
idx=pd.date_range('2022-12-01','2027-01-31')
off=(idx.weekday>=5)|idx.isin(pd.to_datetime(list(kr)))
cal=pd.DataFrame({'유형':np.select([idx.isin(pd.to_datetime(list(kr))),idx.weekday>=5],['공휴일','주말'],'평일'),'off':off},index=idx)
g=cal.groupby(cal.off.ne(cal.off.shift()).cumsum())
cal['길이']=g.off.transform('sum')
cal['일차']=(g.cumcount()+1).where(off,0)
cal['연휴']=cal.길이>=3
def frame(index,line5):
    days=index.normalize()-pd.to_timedelta((index.hour==0).astype(int)*int(line5),unit='D')
    a=cal.loc[days].set_axis(index).copy()
    a['수송일']=days
    return a
def features(a):
    t=a.수송일.dt
    return pd.DataFrame(np.column_stack([np.eye(24)[a.index.hour],np.eye(7)[t.weekday],np.eye(12)[t.month-1],np.eye(31)[t.day-1],a.유형=='공휴일',a.길이,a.일차,a.일차==1,a.일차==a.길이]),index=a.index)
def fit(a,name):
    if name.endswith('+03'):
        ix=pd.DatetimeIndex(a.수송일.unique())+pd.Timedelta(hours=3)
        a=pd.concat([a,pd.DataFrame({'정답':0},index=ix)]).sort_index()
        name=name[:-3]
    model=dict(Ridge=HourRidge,AutoReg=HourAutoReg,Naive=WeeklyNaive,RF=lambda:RandomForestRegressor(n_estimators=60,random_state=42,n_jobs=1),ET=lambda:ExtraTreesRegressor(n_estimators=60,random_state=42,n_jobs=1),XGB=lambda:XGBRegressor(n_estimators=65,max_depth=4,learning_rate=.12,n_jobs=1,random_state=42))[name]()
    model.fit(features(a) if name in ['RF','ET','XGB'] else a[['정답']]*0,a.정답.to_numpy())
    return model
def predict(m,a):
    return np.maximum(0,m.predict(features(a) if hasattr(m,'n_features_in_') else pd.DataFrame(index=a.index,columns=['x'])))
class Bundle:
    def __init__(self,a,choice,line5):
        self.line5=line5
        self.models={k:fit(a[a.연휴 if k=='연휴' else a.유형==k],v) for k,v in choice.items() if v!='기본'}
    def predict(self,index):
        a=frame(pd.DatetimeIndex(index).sort_values(),self.line5)
        out=pd.Series(index=a.index,dtype=float)
        for k,m in self.models.items():
            x=a[a.연휴 if k=='연휴' else a.유형==k]
            if len(x):out.loc[x.index]=predict(m,x)
        return out.loc[index]
