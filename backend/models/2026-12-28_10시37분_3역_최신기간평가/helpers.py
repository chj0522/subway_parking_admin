from backtest import *
events=pd.read_csv(out.parent/'2026-12-22_21시18분_주간재학습_행사거리'/'행사거리.csv',parse_dates=['시작','종료','확인기준일'])
geo={k:g for k,g in events.groupby('역')}
tables=[]


def calendar(st,idx,cutoff):
    f=pd.DataFrame(0.,index=idx,columns='건수 러닝 축제 전시 팝업 첫날 시작전2시간 종료후2시간 운영중 거리감쇠 최소거리km'.split())
    f['최소거리km']=np.nan
    for r in geo[st].itertuples():
        if r.거리km>2 or r.확인기준일>=cutoff:continue
        day=idx.normalize()
        mask=(day>=r.시작)&(day<=r.종료)
        if r.유형=='전시':mask&=idx.weekday!=0
        f.loc[mask,['건수',r.유형]]+=1
        f.loc[mask,'거리감쇠']+=1/(1+r.거리km)
        f.loc[mask,'최소거리km']=np.fmin(f.loc[mask,'최소거리km'],r.거리km)
        f.loc[mask&(day==r.시작),'첫날']+=1
        hour=idx.hour+.5
        end=r.종료시각+(.5*(idx.weekday>=4) if r.행사 in ['김연경2','wave to earth'] else 0)
        f.loc[mask&(hour>=r.시각-2)&(hour<r.시각),'시작전2시간']+=1
        f.loc[mask&(hour>=end)&(hour<end+2),'종료후2시간']+=1
        f.loc[mask&(hour>=r.시각)&(hour<end),'운영중']+=1
    return f

def fit(st,dr,y,start,idx,folder):
    assert y.index.max()<start
    ix=y.index.append(idx)
    grid=pd.date_range('2026-02-01',idx.max(),freq='h')
    c=calendar(st,grid,start)
    ex=c.loc[ix].copy()
    for k in [7,14,21,28]:
        prev=c.shift(24*k).loc[ix]
        ex[f'이전{k}일']=prev.거리감쇠
        if k==7:ex['전주러닝']=prev.러닝
    ex['유입유출가중']=ex.거리감쇠*(ex.시작전2시간 if dr=='하차' else ex.종료후2시간)
    ex['주말가중']=ex.거리감쇠*(ix.weekday>=5)
    m=lag.features(y,ix,'일괄')
    anchor=m.rolling_median_4w
    use=(ix<start)&(anchor>=10)&(m.weeks>=3)
    t=np.log((y.reindex(ix)[use]+1)/(anchor[use]+1)).clip(-.6,.6)
    base=m[['hour','weekday','holiday','off','month','trend_ratio']].copy()
    base['log']=np.log1p(anchor)
    base['ratio']=(m.lag_7+1)/(anchor+1)
    X=base.join(ex).fillna(-1)
    ref=X.loc[idx].copy()
    ref[ex.columns]=0.;ref['최소거리km']=-1.
    ans=pd.DataFrame(index=idx)
    for name,model in [('ET',ExtraTreesRegressor(n_estimators=45,min_samples_leaf=10,random_state=42,n_jobs=2)),('LGB',LGBMRegressor(n_estimators=85,learning_rate=.07,num_leaves=13,min_child_samples=15,random_state=42,verbosity=-1,n_jobs=1,objective='regression_l1'))]:
        model.fit(X.loc[use],t)
        delta=model.predict(X.loc[idx])-model.predict(ref)
        ans[name]=np.where(anchor.loc[idx].fillna(0)<10,0,delta.clip(-.2,.2))
        if folder:
            joblib.dump((model,list(X)),folder/(dr+name+'.joblib'),compress=1)
    if folder:
        tmp=ex.copy();tmp['역']=st;tmp['방향']=dr;tmp['예측시작']=start;tmp['분할']=np.where(ix<start,'train','test')
        tables.append(tmp.reset_index(names='일시'))
    return ans
