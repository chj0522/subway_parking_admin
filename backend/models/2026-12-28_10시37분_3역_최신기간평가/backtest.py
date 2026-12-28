from pathlib import Path
import sys
out=Path(__file__).resolve().parent
prior=out.parent/'2026-12-22_21시29분_주간재학습_최종'
sys.path.insert(0,str(prior))
from evaluate import *
weeks=pd.date_range('2026-12-18',periods=1,freq='7D')
def history(st,dr):
    a=pd.read_csv(out/'입력'/(st+'.csv'))
    a.index=pd.to_datetime(a.date)+pd.to_timedelta(a.hour,unit='h')
    y=a.loc[a.hour.between(4,23),'boarding' if dr=='승차' else 'alighting'].dropna().sort_index()
    assert y.index.is_unique
    return y
def work(arg):
    st,dr=arg
    y=history(st,dr)
    folder=out/st/'주별';folder.mkdir(exist_ok=True,parents=True)
    for lo in weeks:
        file=folder/(str(lo.date())+dr+'.csv')
        if file.exists():continue
        h=y[y.index<lo]
        t=engine.frame(h.index,False);t['정답']=h
        idx=pd.date_range(lo,periods=168,freq='h')
        idx=idx[idx.hour.isin(h.index.hour.unique())]
        v=engine.frame(idx,False)
        assert h.index.max()<lo
        wide=pd.DataFrame(index=idx)
        for mode in ['달력','일괄']:
            models=lag.learn(lag.features(h,h.index,mode),h)
            wide=wide.join(lag.outputs(models,lag.features(h,idx,mode)).add_prefix(mode+'_'))
        for g in ['평일','주말']:
            train=t[t.유형==g]
            j=v.index[(v.유형=='평일')==(g=='평일')]
            x,_=run(train,v.loc[j],st[0],dr,g)
            x=x.join(wide)
            for n in ['RF','LogRF','Q50','W1']:x[n+'_중앙혼합']=(x[n]+x.일괄_최근혼합)/2
            rule=json.loads((prior/st/(g+dr+'.json')).read_text(encoding='utf8'))
            v.loc[j,'기본']=apply(x,rule)
            v.loc[j,'Q50']=x.Q50
            if st==stations[1] and dr=='승차':
                k=j[j.hour==4]
                if len(k):v.loc[k,'기본']=engine.predict(joblib.load(prior/st/(g+dr+'_04.joblib')),v.loc[k])
        assert v.기본.notna().all()
        save(v[['유형','기본','Q50']].reset_index(names='일시'),file)
        print(st,dr,lo.date(),flush=True)
if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=4) as pool:list(pool.map(work,[(s,d) for s in stations for d in ['승차','하차']]))


