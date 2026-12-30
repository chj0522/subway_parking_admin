"""Generate the two-station weekly Plus forecast and a Supabase publication transaction."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT.parent / 'models/plus/2026-12-28_10시37분_3역_최신기간평가'
sys.path.insert(0, str(SOURCE))
import backtest as base
from helpers import fit
import pandas as pd
import numpy as np

SEOUL = timezone(timedelta(hours=9))
STATIONS = {'9호선_여의도역': ('yeouido-9', 'yeouido_line9_data', 4115),
            '신분당선_강남역': ('gangnam-sinbundang', 'shinbundang_data', 4307)}
DR = {'승차': 'boarding', '하차': 'alighting'}
VERSION = 'plus-20261228-two-stations-v1'

def load_histories(origin):
    histories = {}
    for station, (_, folder, code) in STATIONS.items():
        existing = pd.read_csv(SOURCE/'입력'/f'{station}.csv')
        extra = []
        for file in sorted((ROOT/folder/'checkpoints').glob('*.csv')):
            if existing.date.max() < file.stem < str(origin.date()):
                frame = pd.read_csv(file)
                extra.append(frame[frame.station_code.eq(code)])
        data = pd.concat([existing, *extra], ignore_index=True)
        data.index = pd.to_datetime(data.date)+pd.to_timedelta(data.hour, unit='h')
        data = data.loc[data.index < origin].sort_index()
        assert data.index.is_unique
        for direction, column in DR.items():
            histories[station,direction] = data.loc[data.hour.between(4,23),column].dropna()
    return histories

def shape_candidate(history, stamps, baseline):
    matrix = history.to_frame('value')
    matrix['day'] = matrix.index.normalize()
    matrix['hour'] = matrix.index.hour
    matrix = matrix.pivot(index='day',columns='hour',values='value').reindex(columns=range(5,24)).dropna()
    total = matrix.sum(axis=1)
    share = matrix.div(total.replace(0,np.nan),axis=0)
    prediction = baseline.copy()
    for day in stamps.normalize().unique():
        refs = [day-pd.Timedelta(weeks=k) for k in range(1,9)]
        levels = total.reindex(refs[:4])
        profile = share.reindex(refs).median()
        if levels.notna().sum()<2 or not profile.sum()>0:
            continue
        ix = stamps[(stamps.normalize()==day)&(stamps.hour>=5)]
        proposal = levels.median()*profile.reindex(ix.hour).to_numpy()/profile.sum()
        prediction.loc[ix] = (baseline.loc[ix]+proposal)/2
    return prediction

def bias_candidate(prior, stamps, baseline):
    prediction = baseline.copy()
    for stamp in stamps[stamps.hour>=5]:
        match = prior[(prior.일시.dt.hour==stamp.hour)&
                      ((prior.일시.dt.weekday>=5)==(stamp.weekday()>=5))&
                      prior.예측값.gt(0)&prior.일시.lt(stamp)]
        error = (match.실제값/match.예측값-1).tail(12)
        if len(error)>=6 and max(error.gt(0).mean(),error.lt(0).mean())>=.75 and abs(error.median())>=.08:
            prediction.loc[stamp]=baseline.loc[stamp]*(1+.65*error.median().clip(-.25,.25))
    return prediction

def choose_groups(prior, history, station, origin):
    # Rebuild the preceding validation candidates from their own forecast origins.
    old = prior[prior.일시.ge(origin-pd.Timedelta(weeks=3))].copy()
    parts=[]
    for past_origin, block in old.groupby('예측기준일'):
        b=block.set_index('일시').예측값
        if station.startswith('9'):
            yhat=shape_candidate(history[history.index<past_origin],b.index,b)
        else:
            yhat=bias_candidate(prior[prior.일시.lt(past_origin)],b.index,b)
        parts.append(block.assign(candidate=yhat.to_numpy()))
    selected=set()
    if not parts:
        return selected
    v=pd.concat(parts)
    for group, block in v.groupby([v.일시.dt.weekday.ge(5),v.일시.dt.hour]):
        if len(block)<4:
            continue
        y=block.실제값
        old_error=(y-block.예측값).abs()
        new_error=(y-block.candidate).abs()
        if (old_error/y).mean()>=.10 and (10*old_error>y).mean()>=.35:
            if ((new_error/y).mean(),new_error.mean())<((old_error/y).mean(),old_error.mean()):
                selected.add(group)
    return selected

def generate(output, origin, generated):
    histories=load_histories(origin)
    prior=pd.read_csv(SOURCE/'12주_통합.csv',parse_dates=['일시','예측기준일'])
    prior=prior[prior.일시.lt(origin)].sort_values('일시')
    base.out=output/'base_cache'
    base.weeks=pd.DatetimeIndex([origin])
    base.history=lambda st,dr: histories[st,dr]
    prediction_frames=[]
    input_dates={}
    rules={}
    for (station,direction),history in histories.items():
        cache=base.out/station/'주별'/f'{origin.date()}{direction}.csv'
        # Refresh the cache for this run if source checkpoints have changed.
        cache.unlink(missing_ok=True)
        base.work((station,direction))
        data=pd.read_csv(cache,parse_dates=['일시']).set_index('일시')
        b=data.기본.copy()
        ix=b.index
        if station.startswith('9') and direction=='하차':
            for t in ix[ix.hour==23]:
                u=history[(history.index.hour>=21)&((history.index.weekday>=5)==(t.weekday()>=5))]
                w=u[u.index>=origin-pd.Timedelta(days=7)]
                if len(w):
                    ratio=np.nanmedian(w.values/np.maximum(u.reindex(w.index-pd.Timedelta(days=7)).values,1))
                    previous=history.get(t-pd.Timedelta(days=7),history.get(t-pd.Timedelta(days=14)))
                    if pd.notna(previous) and np.isfinite(ratio):
                        b.loc[t]=previous*ratio**1.5
        if not station.startswith('9'):
            b*=np.exp(fit(station,direction,history,origin,ix,None).LGB)
        ref=prior[prior.역.eq(station)&prior.방향.eq(direction)]
        accepted=choose_groups(ref,history,station,origin)
        alternate=shape_candidate(history,ix,b) if station.startswith('9') else bias_candidate(ref,ix,b)
        mask=[h>=5 and (w>=5,h) in accepted for w,h in zip(ix.weekday,ix.hour)]
        values=b.where(~np.asarray(mask),alternate)
        assert np.isfinite(values).all() and values.ge(0).all()
        prediction_frames.append(pd.DataFrame({'station_line_id':STATIONS[station][0],'target_at':ix,'direction':DR[direction],'prediction':values.to_numpy()}))
        input_dates[station+direction]=str(history.index.max())
        rules[station+direction]=[[bool(w),int(h)] for w,h in sorted(accepted)]
    generated=datetime.now(SEOUL)
    result=pd.concat(prediction_frames)
    result['target_at']=result.target_at.dt.tz_localize(SEOUL)
    result=result[result.target_at.ge(generated)]
    if result.empty:
        raise ValueError('예측 주간에 생성 시각 이후 대상 행이 없습니다.')
    wide=result.pivot(index=['station_line_id','target_at'],columns='direction',values='prediction').reset_index()
    wide['target_at']=wide.target_at.map(lambda v:v.isoformat())
    records=json.loads(wide.to_json(orient='records',double_precision=15))
    output.mkdir(parents=True,exist_ok=True)
    payload=dict(version=VERSION,generated_at=generated.isoformat(),origin_at=origin.tz_localize(SEOUL).isoformat(),
                 input_dates=input_dates,rules=rules,rows=records)
    (output/'latest.json').write_text(json.dumps(payload,ensure_ascii=False),encoding='utf8')
    return payload

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'supabase/forecast/output')
    args=parser.parse_args()
    generated=datetime.now(SEOUL)
    origin=pd.Timestamp(generated.date())
    p=generate(args.output.resolve(),origin,generated)
    from publish import write_sql
    write_sql(p,args.output.resolve())
    print(f"예측 {len(p['rows'])}행 생성")

if __name__=='__main__':
    main()
