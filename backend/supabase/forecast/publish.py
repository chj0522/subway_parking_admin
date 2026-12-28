from datetime import datetime, timedelta
import hashlib
import json
import os
import subprocess
from pathlib import Path

def literal(value):
    return "'" + value.replace("'", "''") + "'"

def write_sql(payload, output):
    version = literal(payload['version'])
    generated = literal(payload['generated_at'])
    origin = literal(payload['origin_at'])
    until = literal((datetime.fromisoformat(payload['origin_at'])+timedelta(days=7)).isoformat())
    signature = hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()[:20]
    key = literal('live-plus/'+signature)
    packed = literal(json.dumps(payload['rows'],ensure_ascii=False,separators=(',',':')))
    inputs = literal(json.dumps({k:payload[k] for k in ['input_dates','rules']},ensure_ascii=False))
    sql = f"""begin;
insert into subway_private.forecast_runs
  (run_key,model_version,run_kind,forecast_origin_at,generated_at,history_cutoff_at,target_from,target_until,status,input_manifest)
values ({key},{version},'live',{origin},{generated},{origin}::timestamptz-interval '1 second',
        {origin},{until},'ready',{inputs}::jsonb)
on conflict (run_key) do nothing;

insert into public.station_prediction
  (run_id,model_version,generated_at,station_line_id,target_at,boarding,alighting)
select r.id,r.model_version,r.generated_at,p.station_line_id,p.target_at,p.boarding,p.alighting
from jsonb_to_recordset({packed}::jsonb)
  as p(station_line_id text,target_at timestamptz,boarding double precision,alighting double precision)
cross join subway_private.forecast_runs r
where r.run_key={key}
  and p.station_line_id in ('yeouido-9','gangnam-sinbundang')
on conflict (run_id,station_line_id,target_at) do nothing;

insert into public.station_publication (station_line_id,target_at,run_id)
select p.station_line_id,p.target_at,p.run_id
from public.station_prediction p
join subway_private.forecast_runs r on r.id=p.run_id
where r.run_key={key} and p.target_at>=now()
on conflict (station_line_id,target_at) do update set run_id=excluded.run_id,published_at=now()
where exists (
  select 1 from subway_private.forecast_runs old_run, subway_private.forecast_runs new_run
  where old_run.id=station_publication.run_id and new_run.id=excluded.run_id
    and new_run.generated_at>old_run.generated_at
);
commit;
"""
    path=output/'publish_plus.sql'
    path.write_text(sql,encoding='utf8')
    return path

def main():
    output=Path(__file__).resolve().parent/'output'
    path=output/'publish_plus.sql'
    if not path.exists():
        raise SystemExit('먼저 generate_plus.py를 실행하세요.')
    if not os.environ.get('PGHOST'):
        raise SystemExit('PGHOST, PGUSER, PGDATABASE와 서버 측 인증을 설정하세요.')
    subprocess.run(['psql','-w','-v','ON_ERROR_STOP=1','-f',str(path)],check=True,
                   env={**os.environ,'PGSSLMODE':os.environ.get('PGSSLMODE','require')})

if __name__=='__main__':
    main()
