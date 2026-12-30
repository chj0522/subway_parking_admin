"""Admin-only model execution and publication.

Run from the admin repository:
python scripts/publish_models.py --facility parking-1 [--publish]
python scripts/publish_models.py --facility gangnam-2 --day YYYY-MM-DD [--publish]
python scripts/publish_models.py --facility yeouido-5 --input actual-input.json [--publish]
For 9호선/신분당선 use --facility plus (publishes both lines).
"""
import argparse
from datetime import date, datetime, timezone, timedelta
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4


ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
SEOUL=timezone(timedelta(hours=9))

def q(value):
    return "'" + str(value).replace("'","''") + "'"

def finite(value):
    if not isinstance(value,(int,float)) or not math.isfinite(value) or value<0:
        raise ValueError("Invalid model output")
    return value

def parking_sql(number):
    package="station_1_parking" if number==1 else "station_2_pariking"
    module=importlib.import_module("models.facilities."+package+".forecast")
    payload=module.forecast()
    if payload.get("실측지연"):
        raise ValueError("Parking observations are stale; publication stopped")
    artifact=module.HERE/"models"/("parking_lot"+str(number)+".joblib")
    version="parking-"+str(number)+"-"+hashlib.sha256(artifact.read_bytes()).hexdigest()[:12]
    capacity=int(payload["최대_주차가능대수"])
    if capacity<=0: raise ValueError("Invalid capacity")
    generated=datetime.now(SEOUL)
    rows={}
    # Near-term 10-minute results override hourly forecasts at matching times.
    for row in payload["72시간예측"]:
        rows[row["시각"]]=row["예측_주차가능대수"]
    for row in payload["도착예측"]:
        rows[row["도착시각"]]=row["예측_주차가능대수"]
    values=[]
    for stamp,value in rows.items():
        target=datetime.fromisoformat(stamp)
        if target.tzinfo is None:target=target.replace(tzinfo=SEOUL)
        if target<=generated:continue
        available=int(finite(value))
        if available>capacity:raise ValueError("Prediction exceeds model capacity")
        values.append(f"({q('parking-'+str(number))},{q(target.isoformat())},{q(generated.isoformat())},{capacity},{available},{q(version)})")
    if not values:raise ValueError("No future predictions")
    return "begin;\ninsert into public.parking_prediction (parking_id,target_at,generated_at,capacity,available,model_version) values\n"+",\n".join(values)+"\non conflict (parking_id,target_at,generated_at) do nothing;\ncommit;"

def gangnam_sql(day):
    import holidays
    group="주말공휴일" if day.weekday()>=5 or day in holidays.KR(years=day.year) else "평일"
    module=importlib.import_module("models.facilities.station_2line_subway."+group+".app.service")
    payload=module.forecast_day(day)
    now=datetime.now(SEOUL)
    rows=[]
    for row in payload["rows"]:
        label=row.get("time_slot","")
        if label=="06시이전":continue  # Never split an aggregate into invented hourly counts.
        hour=int(label[:2])
        target=datetime(day.year,day.month,day.day,hour,tzinfo=SEOUL)
        if target>now: rows.append((target,float(finite(row["boarding"])),float(finite(row["alighting"]))))
    if not rows:raise ValueError("No future hourly predictions")
    signature=hashlib.sha256(json.dumps(payload,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
    version="admin-gangnam-2-"+signature[:12]
    run=str(uuid4())
    stamp=q(now.isoformat())
    manifest=q(json.dumps({"source":"trained_model","day_type":group,"aggregate_before_06_not_published":True},ensure_ascii=False))
    values=",".join(f"({q(run)}::uuid,{q(version)},{stamp},'gangnam-2',{q(t.isoformat())},{b},{a})" for t,b,a in rows)
    return f"""begin;
insert into public.station_lines(id,station_id,station_name,line_code,station_code)
values ('gangnam-2','gangnam','강남역','2',222) on conflict(id) do nothing;
insert into subway_private.model_versions(model_version,model_key,artifact_uri,artifact_sha256,feature_schema,rules)
values ({q(version)},'basic','admin:models/facilities/station_2line_subway',{q(signature)},'{{"station_line_id":"gangnam-2"}}','{{}}')
on conflict(model_version) do nothing;
insert into subway_private.forecast_runs(id,run_key,model_version,run_kind,forecast_origin_at,generated_at,history_cutoff_at,target_from,target_until,status,input_manifest)
values ({q(run)}::uuid,{q("admin/"+run)},{q(version)},'live',{stamp},{stamp},{stamp},{q(rows[0][0].isoformat())},{q(rows[-1][0].isoformat())}::timestamptz+interval '1 hour','ready',{manifest}::jsonb);
insert into public.station_prediction(run_id,model_version,generated_at,station_line_id,target_at,boarding,alighting) values {values};
insert into public.station_publication(station_line_id,target_at,run_id)
select station_line_id,target_at,run_id from public.station_prediction where run_id={q(run)}::uuid
on conflict(station_line_id,target_at) do update set run_id=excluded.run_id,published_at=now()
where exists(select 1 from subway_private.forecast_runs old where old.id=station_publication.run_id and old.generated_at<{stamp}::timestamptz);
commit;"""

def plus_sql():
    from backend.supabase.forecast.generate_plus import generate, pd
    from backend.supabase.forecast.publish import write_sql
    output=ROOT.parent/"output"/"predictions"/"plus"
    now=datetime.now(SEOUL)
    payload=generate(output,pd.Timestamp(now.date()),now)
    return write_sql(payload,output).read_text(encoding="utf-8")

def prepare_line5(project):
    """Read verified DB observations. Never invent missing history."""
    from models.facilities.station_5line_subway.app.main import day_type
    from models.facilities.station_5line_subway.app.weather import get_forecast
    now=datetime.now(SEOUL)
    target=now.replace(minute=0,second=0,microsecond=0)+timedelta(hours=1)
    if target.hour not in range(6,24):raise ValueError("5호선 예측 운영 시간 밖입니다.")
    if day_type(target.date())[0]=="명절·연휴":raise ValueError("5호선 명절·연휴는 모델 미지원")
    start=(target-timedelta(days=7)).isoformat()
    sql=("select target_at,boarding,alighting,known_at,collected_at from public.station_actual "
         "where station_line_id='yeouido-5' and quality='complete' "
         f"and target_at>={q(start)}::timestamptz and target_at<{q(now.isoformat())}::timestamptz "
         "and known_at<=now() order by target_at")
    cli="npx.cmd" if os.name=="nt" else "npx"
    response=subprocess.run([cli,"--yes","supabase","db","query","--remote="+project,"--read-only","--output-format","json",sql],
        check=True,capture_output=True,text=True,encoding="utf-8")
    # The CLI may place target/status output on either stream in non-interactive tasks.
    result=None
    for text in (response.stdout,response.stderr):
        for index,char in enumerate(text):
            if char not in "[{":continue
            try:
                value,_=json.JSONDecoder().raw_decode(text[index:])
                if isinstance(value,list) and all(isinstance(row,dict) for row in value):
                    result=value
                    break
                if isinstance(value,dict) and "rows" in value:
                    result=value["rows"]
                    break
            except ValueError:
                pass
        if result is not None:break
    if result is None:
        raise ValueError("5호선 DB 조회 결과를 읽지 못했습니다. Supabase CLI 로그인과 출력 형식을 확인하세요.")
    rows=result
    history=[]
    for row in rows:
        stamp=datetime.fromisoformat(row["target_at"])
        available=max(datetime.fromisoformat(row["known_at"]),datetime.fromisoformat(row["collected_at"]))
        if available<=now:
            history.append({"interval_start":stamp.isoformat(),"available_at":available.isoformat(),
                            "boarding":row["boarding"],"alighting":row["alighting"]})
    if not any(datetime.fromisoformat(r["interval_start"]).hour==target.hour for r in history):
        raise ValueError("5호선 실제 동일 시간대 승하차 이력이 없습니다. 운영 게시하지 않습니다.")
    weather=None
    if day_type(target.date())[0]!="평일":
        os.environ.setdefault("SUPABASE_URL","https://"+project+".supabase.co")
        weather=get_forecast(target)
        weather={k:(v.isoformat() if isinstance(v,datetime) else v) for k,v in weather.items()}
    payload={"target_time":target.isoformat(),"issued_at":datetime.now(SEOUL).isoformat(),"history":history,"weather":weather}
    return payload
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--facility",required=True,choices=["parking-1","parking-3","gangnam-2","yeouido-5","plus"])
    parser.add_argument("--day",type=date.fromisoformat,default=datetime.now(SEOUL).date())
    parser.add_argument("--input",type=Path)
    parser.add_argument("--auto-input",action="store_true",help="Read verified line 5 observations from DB")
    parser.add_argument("--publish",action="store_true")
    parser.add_argument("--project-ref",default=os.getenv("SUPABASE_PROJECT_REF"))
    args=parser.parse_args()
    if args.facility.startswith("parking-"):
        sql=parking_sql(int(args.facility[-1]))
    elif args.facility=="gangnam-2":
        sql=gangnam_sql(args.day)
    elif args.facility=="plus":
        sql=plus_sql()
    else:
        from models.facilities.station_5line_subway.app.main import ForecastRequest
        from models.facilities.station_5line_subway.app.publisher import make_record,publication_sql
        if args.auto_input:
            if not args.project_ref:parser.error("--auto-input requires --project-ref")
            request=ForecastRequest.model_validate(prepare_line5(args.project_ref))
        else:
            if not args.input:parser.error("--input with actual hourly history is required")
            request=ForecastRequest.model_validate_json(args.input.read_text(encoding="utf-8-sig"))
        sql=publication_sql(make_record(request))
    output=ROOT.parent/"output"/"predictions"/(args.facility+".sql")
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(sql,encoding="utf-8")
    print("SQL prepared:",output)
    if args.publish:
        if os.getenv("PGHOST"):
            subprocess.run(["psql","-w","-v","ON_ERROR_STOP=1","-f",str(output)],check=True,
                           env={**os.environ,"PGSSLMODE":os.getenv("PGSSLMODE","require")})
        elif args.project_ref:
            cli="npx.cmd" if os.name=="nt" else "npx"
            subprocess.run([cli,"--yes","supabase","db","query","--remote="+args.project_ref,
                            "--file",str(output),"--yes"],check=True)
        else:
            parser.error("--publish requires PGHOST credentials or --project-ref with Supabase CLI login")
        print("Published",args.facility)

if __name__=="__main__":
    main()
