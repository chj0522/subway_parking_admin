from pathlib import Path
from datetime import timedelta
import csv, json, hashlib, uuid

root = Path(__file__).resolve().parents[2]
bundle = root.parent / 'models/plus/2026-12-28_17시19분_기본_플러스_모델조합'
folder = bundle / '플러스'
station_ids = {'9호선_여의도역': 'yeouido-9', '신분당선_강남역': 'gangnam-sinbundang'}
version = 'plus-20261228-two-stations-v1'
def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))
def sql_json(data):
    return "'" + json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace("'", "''") + "'::jsonb"
predictions = {}
for row in rows(folder / '12주_예측.csv'):
    station = station_ids.get(row['역'])
    if station is None:
        continue
    key = (station, row['일시'].replace(' ', 'T') + '+09:00', row['예측기준일'] + 'T00:00:00+09:00')
    item = predictions.setdefault(key, dict(zip(['station_line_id','target_at','origin_at'],key)))
    direction = {'승차':'boarding','하차':'alighting'}[row['방향']]
    assert direction not in item
    item[direction] = float(row['예측값'])
assert sum('boarding' in x for x in predictions.values()) + sum('alighting' in x for x in predictions.values()) == 6286
evaluations = []
end = max(item['target_at'][:10] for item in predictions.values())
from datetime import date
for row in rows(folder / '12_8_4_1주_성능.csv'):
    station = station_ids.get(row['역'])
    if station is None:
        continue
    k = int(row['주'])
    evaluations.append(dict(id=str(uuid.uuid5(uuid.NAMESPACE_URL, f'{version}/{station}/{k}')),
        station_line_id=station, period_from=str(date.fromisoformat(end)-timedelta(days=7*k-1)), period_until=end,
        observation_count=int(row['N']), mape=float(row['MAPE']), mae=float(row['MAE']), r2=float(row['R2']),
        over_10_count=int(row['초과건수']), window_weeks=k))
assert len(evaluations)==8
definition = bundle/'조합정의.json'
uri = 'repo:' + definition.relative_to(root).as_posix()
evidence = 'repo:' + (folder/'12_8_4_1주_성능.csv').relative_to(root).as_posix()
rules = sql_json({'yeouido-9':'일합계비중','gangnam-sinbundang':'반복방향','base':'기본','scope':'saved_walk_forward_backtest'})
features = sql_json({'yeouido-9':['기존 예측','과거 동일 요일 4주 일합계','과거 동일 요일 8주 시간 비중'],'gangnam-sinbundang':['기존 예측','예측 기준 전 동일 요일 유형 및 시간 과거 잔차 방향·중앙값']})
sql = f"""begin;

insert into subway_private.model_versions
  (model_version, model_key, artifact_uri, artifact_sha256, feature_schema, rules)
values ('{version}', 'plus', '{uri}', '{hashlib.sha256(definition.read_bytes()).hexdigest()}', {features}, {rules})
on conflict (model_version) do nothing;

create temporary table plus_stage on commit drop as
select * from jsonb_to_recordset({sql_json(list(predictions.values()))})
as x(station_line_id text,target_at timestamptz,origin_at timestamptz,boarding double precision,alighting double precision);

insert into subway_private.forecast_runs
  (run_key,model_version,run_kind,forecast_origin_at,history_cutoff_at,target_from,target_until,status,input_manifest)
select '{version}/' || to_char(origin_at at time zone 'Asia/Seoul','YYYY-MM-DD'),
  '{version}','backtest',origin_at,origin_at-interval '1 second',origin_at,origin_at+interval '7 days','ready',
  jsonb_build_object('source','saved_plus_backtest','generated_at_semantics','import time',
    'history_cutoff_semantics','exclusive forecast origin; actual availability was not simulated')
from (select distinct origin_at from plus_stage) origins
on conflict (run_key) do nothing;

insert into public.station_prediction
  (run_id,model_version,generated_at,station_line_id,target_at,boarding,alighting)
select r.id,r.model_version,r.generated_at,p.station_line_id,p.target_at,p.boarding,p.alighting
from plus_stage p
join subway_private.forecast_runs r on r.run_key =
  '{version}/' || to_char(p.origin_at at time zone 'Asia/Seoul','YYYY-MM-DD')
on conflict (run_id,station_line_id,target_at) do nothing;

insert into subway_private.forecast_evaluations
  (id,model_version,station_line_id,period_from,period_until,direction,observation_count,mape,mae,r2,over_10_count,evaluation_spec,evidence_uri)
select id,'{version}',station_line_id,period_from,period_until,'both',observation_count,mape,mae,r2,over_10_count,
  jsonb_build_object('window_weeks',window_weeks,'min_actual_exclusive',10,'common_rows','original three-station common observations',
    'window_end_inclusive',true,'selection','historical validation MAPE then MAE'),'{evidence}'
from jsonb_to_recordset({sql_json(evaluations)})
as x(id uuid,station_line_id text,period_from date,period_until date,observation_count integer,
     mape double precision,mae double precision,r2 double precision,over_10_count integer,window_weeks integer)
on conflict (id) do nothing;

commit;
"""
(root/'supabase/imports/plus_9호선_신분당선.sql').write_text(sql,encoding='utf8')
print(len(predictions), len(evaluations))
