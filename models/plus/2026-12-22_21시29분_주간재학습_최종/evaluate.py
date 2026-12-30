from train import *
def rank(y,v):
    e=np.abs(np.asarray(y)-np.asarray(v))
    return (-int((e*10<=np.asarray(y)).sum()),float(e.mean()))
def mix(x,rule):
    a,b,w,k=rule
    return k*(x[a].to_numpy()*w+x[b].to_numpy()*(1-w))
def apply(x,rule):
    ans=mix(x,rule['기본'])
    for h,r in rule['시간'].items():
        loc=x.index.hour==int(h)
        ans[loc]=mix(x[loc],r)
    return ans
def plans(x,y,st,group,dr):
    orig=json.loads((root/'baseline.json').read_text(encoding='utf8'))[st]['base'][dr][group]
    single=lambda n:[n,n,1.,1.]
    names=list(x)
    top=lambda seq:min(seq,key=lambda n:rank(y,x[n]))
    basic=[n for n in names if not n.startswith(('Log','W','Q','Event'))]
    def plain(n):return {'기본':single(n),'시간':{}}
    best=top(names)
    rules={'A':plain(orig),'B':plain(top(basic)),'C':plain(top([n for n in names if n.startswith('Log')])),'D':plain(top([n for n in names if n.startswith('W')])),'F':plain(top([n for n in names if n.startswith('Q')])),'H':plain('EventRF' if 'EventRF' in names else best),'단일':plain(best)}
    for tag,prefix in [('달력','달력_'),('과거','일괄_')]:
        rules[tag]=plain(top([n for n in names if n.startswith(prefix)]))
    for label in ['E','G','I']:rules[label]=plain(best)
    for hour in sorted(x.index.hour.unique()):
        z=x[x.index.hour==hour];t=y.loc[z.index]
        if len(z)<5:continue
        hh=str(hour)
        order=sorted(names,key=lambda n:rank(t,z[n]))
        rules['G']['시간'][hh]=single(order[0])
        pool=[single(best)]+[[best,best,1.,k/100] for k in range(80,121,2)]
        rules['E']['시간'][hh]=min(pool,key=lambda q:rank(t,mix(z,q)))
        pool=[single(order[0]),rules['E']['시간'][hh]]
        for i,n in enumerate(order[:4]):
            for j in order[i+1:4]:
                pool.extend([[n,j,w,1.] for w in [.25,.5,.75]])
        chosen=min(pool,key=lambda q:rank(t,mix(z,q)))
        pool.extend([chosen[:3]+[k/100] for k in range(90,111,2)])
        rules['I']['시간'][hh]=min(pool,key=lambda q:rank(t,mix(z,q)))
    if st.startswith('9') and dr=='승차':
        for r in rules.values():r['시간']['4']=single(orig)
    return rules
def replay(f,idx):
    obj=joblib.load(f);hist=obj['hist']
    assert hist.index.max()<idx.min()
    a=engine.frame(idx,False)
    z=pd.DataFrame(index=idx)
    for mode in ['달력','일괄']:
        z=z.join(lag.outputs(obj[mode],lag.features(hist,idx,mode)).add_prefix(mode+'_'))
    for n,m in obj['models'].items():
        if n in ['AutoReg','AutoReg+03','Naive','Ridge','Ridge+03']:v=engine.predict(m,a)
        else:
            raw=m.predict(features(a,n=='EventRF'))
            v=np.maximum(0,np.expm1(raw) if n.startswith('Log') else raw)
        z[n]=v
    for n in ['RF','LogRF','Q50','W1']:
        z[n+'_중앙혼합']=(z[n]+z['일괄_최근혼합'])/2
    ans=pd.Series(apply(z,obj['rule']),index=idx)
    if obj['fixed'] is not None:
        ix=idx[idx.hour==4]
        ans.loc[ix]=obj['fixed'].loc[ix]
    return ans
def main():
    choices=[];scores=[];hours=[];cv=[];joined=[];splits=[];candidates=[]
    fix=pd.read_csv(root/'이전예측.csv',parse_dates=['일시'])
    fix=fix[(fix.역=='9호선_여의도역')&(fix.방향=='승차')&(fix.일시.dt.hour==4)].set_index('일시').단계0
    for st in stations:
        d=root/st;pieces=[]
        for dr in ['승차','하차']:
            a=data(st,dr)
            train=a[a.index<cut];test=a[a.index>=cut]
            splits.append([st,dr,train.index.min().date(),train.index.max().date(),train.수송일.nunique(),len(train),len(test)])
            pred,pack=joblib.load(d/(dr+'.cache'))
            assert pack['hist'].index.equals(train.index)
            assert pred[pred.fold==5].index.equals(test.index)
            lock=st.startswith('9') and dr=='승차'
            for group in ['평일','주말']:
                name=group+dr
                x=pred.loc[a.loc[pred.index,'유형']==group].copy()
                f=x.pop('fold')
                if lock:
                    mask=x.index.hour==4
                    x.loc[mask,:]=np.repeat(x.loc[mask,['RF']].to_numpy(),len(x.columns),axis=1)
                o=x[f<5];b=x[f==5]
                y=train.loc[o.index,'정답']
                for n in o:candidates.append([st,name,n,*score(y,o[n])])
                vs=[]
                for i in [2,3,4]:
                    u=o[f.loc[o.index]<i];v=o[f.loc[o.index]==i]
                    q=plans(u,y.loc[u.index],st,group,dr)
                    vs.append(pd.DataFrame({k:apply(v,r) for k,r in q.items()},index=v.index))
                val=pd.concat(vs);vy=y.loc[val.index]
                winner=min(val,key=lambda n:rank(vy,val[n]))
                for n in val:cv.append([st,name,n,n==winner,*score(vy,val[n])])
                rules=plans(o,y,st,group,dr)
                rule=rules[winner]
                choices.append([st,name,winner,rule['기본'][0],len(rule['시간']),len(vy),score(vy,val[winner])[2]])
                modelpath=d/(name+'.joblib')
                joblib.dump(dict(hist=pack['hist'],models=pack[group],달력=pack['달력'],일괄=pack['일괄'],rule=rule,fixed=fix if lock else None),modelpath,compress=1)
                (d/(name+'.json')).write_text(json.dumps(rule,ensure_ascii=False,indent=2),encoding='utf8')
                z=pd.DataFrame(index=b.index)
                z['역']=st;z['방향']=dr;z['그룹']=name;z['시간']=b.index.hour
                z['전략']=winner
                z['모델']=[str(rule['시간'].get(str(i.hour),rule['기본'])) for i in b.index]
                for k,r in rules.items():z[k]=apply(b,r)
                if lock:
                    ix=b.index[b.index.hour==4]
                    for k in rules:z.loc[ix,k]=fix.loc[ix]
                    z.loc[ix,'모델']='기존 04시 유지'
                z['예측값']=z[winner]
                np.testing.assert_allclose(z.예측값,replay(modelpath,b.index),atol=1e-5)
                z['실제값']=test.loc[b.index,'정답']
                z['절대오차']=(z.실제값-z.예측값).abs()
                z['충족']=z.절대오차*10<=z.실제값
                z['절대오차율_pct']=100*z.절대오차/z.실제값.replace(0,np.nan)
                pieces.append(z)
                save(z.reset_index(),d/f'test_{name}.csv')
        a=pd.concat(pieces).sort_index().reset_index()
        assert not a.duplicated(['일시','방향']).any()
        save(a,d/'test_전체.csv');joined.append(a)
        for group,z in [('전체',a),*a.groupby('그룹'),*a.groupby('방향')]:
            for n in ['예측값','과거','달력','A','단일','I']:
                scores.append([st,group,n,*score(z.실제값,z[n])])
        for (dr,h),z in a.groupby(['방향','시간']):hours.append([st,dr,h,*score(z.실제값,z.예측값)])
        print(st,'verified',len(a),flush=True)
    s=pd.DataFrame(scores,columns=['역','그룹','방식']+cols)
    tabs={'성능':s[s.방식=='예측값'],'모델선정':pd.DataFrame(choices,columns=['역','그룹','전략','기본후보','시간규칙수','검증건','검증충족률']),'비교':s,'분할':pd.DataFrame(splits,columns=['역','방향','첫날','학습끝','학습일수','학습건','테스트건']),'시간별':pd.DataFrame(hours,columns=['역','방향','시간']+cols),'순차검증':pd.DataFrame(cv,columns=['역','그룹','전략','선정']+cols),'후보검증':pd.DataFrame(candidates,columns=['역','그룹','후보']+cols),'통합예측':pd.concat(joined)}
    for k,v in tabs.items():save(v,root/(k+'.csv'))
    print(s[(s.그룹=='전체')&s.방식.isin(['예측값','달력','과거'])].round(3).to_string(index=False))
if __name__=='__main__':main()
