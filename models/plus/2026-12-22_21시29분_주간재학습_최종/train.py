from candidates import *
import lag
from concurrent.futures import ProcessPoolExecutor
cut=pd.Timestamp('2026-12-18')
stations=['5호선_여의도역','9호선_여의도역','신분당선_강남역']
def prepare(st):
    d=root/st;d.mkdir(exist_ok=True)
    if (d/'관측.csv').exists():return
    a=pd.read_csv(root.parents[2]/'backend'/'Data'/(st+'.csv'))
    assert a.date.str.startswith('2026-').all()
    use=a.hour.between(4,23)&(a.date<='2026-12-17')
    save(a[~use],d/'미지원.csv')
    a=a[use].copy()
    a['일시']=pd.to_datetime(a.date)+pd.to_timedelta(a.hour,unit='h')
    assert a.일시.is_unique and a.일시.max().normalize()==cut-pd.Timedelta(days=1)
    a['분할']=np.where(a.일시<cut,'train','test')
    save(a.sort_values('일시'),d/'관측.csv')
    save(a[a.boarding.isna()|a.alighting.isna()],d/'결측.csv')
def data(st,dr):
    a=pd.read_csv(root/st/'관측.csv',parse_dates=['일시']).set_index('일시')
    y=a['boarding' if dr=='승차' else 'alighting'].dropna()
    x=engine.frame(y.index,False);x['정답']=y
    return x
def task(arg):
    st,dr=arg;d=root/st
    a=data(st,dr);folds=[];pack={}
    for i in [5]:
        lo=cut-pd.Timedelta(weeks=5-i)
        t=a[a.index<lo];idx=pd.date_range(lo,periods=168,freq='h')
        idx=idx[idx.hour.isin(t.index.hour.unique())]
        v=engine.frame(idx,False)
        assert t.index.max()<lo and v.수송일.nunique()==(6 if st.startswith("9") and lo<=pd.Timestamp("2026-11-21")<lo+pd.Timedelta(days=7) else 7)
        vs=[]
        for mode in ['달력','일괄']:
            X=lag.features(t.정답,t.index,mode)
            V=lag.features(t.정답,v.index,mode)
            models=lag.learn(X,t.정답)
            vs.append(lag.outputs(models,V).add_prefix(mode+'_'))
            if i==5:pack[mode]=models
        wide=pd.concat(vs,axis=1)
        for group in ['평일','주말']:
            train=t[t.유형==group];valid=v[v.유형==group]
            z,models=run(train,valid,st[0],dr,group)
            if i==5:pack[group]=models
            u=z.astype(float).join(wide)
            for n in ['RF','LogRF','Q50','W1']:
                u[n+'_중앙혼합']=(u[n]+wide.loc[u.index,'일괄_최근혼합'])/2
            u['fold']=i
            folds.append(u)
        print(st,dr,i,flush=True)
    pack['hist']=t.정답
    out=pd.concat(folds).sort_index()
    assert out.index.is_unique and out.notna().all().all()
    joblib.dump((out,pack),d/(dr+'.cache'),compress=1)
if __name__=='__main__':
    for st in stations:prepare(st)
    args=[(s,k) for s in stations for k in ['승차','하차'] if not (root/s/(k+'.cache')).exists()]
    with ProcessPoolExecutor(max_workers=4) as pool:list(pool.map(task,args))
