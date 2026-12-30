"""Single scheduled tick. Model dependencies are isolated per facility."""
import argparse
from datetime import datetime,timedelta,timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
STATE=ROOT/"output"/"scheduler"
SEOUL=timezone(timedelta(hours=9))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--project-ref",required=True)
    parser.add_argument("--publish",action="store_true")
    parser.add_argument("--force",action="store_true")
    parser.add_argument("--only",choices=["parking-1","parking-3","gangnam-2","yeouido-5","plus"])
    parser.add_argument("--plan",action="store_true")
    args=parser.parse_args()
    uv=shutil.which("uv") or str(Path.home()/".local/bin/uv.exe")
    now=datetime.now(SEOUL)
    jobs=[
        ("parking-1","models/facilities/station_1_parking/requirements.txt",600,[]),
        ("parking-3","models/facilities/station_1_parking/requirements.txt",600,[]),
        ("gangnam-2","models/facilities/requirements_integrated.txt",86400,["--day",now.date().isoformat()]),
        ("gangnam-2","models/facilities/requirements_integrated.txt",86400,["--day",(now+timedelta(days=1)).date().isoformat()]),
        ("plus","scripts/requirements_plus.txt",21600,[]),
        ("yeouido-5","models/facilities/station_5line_subway/requirements.txt",600,["--auto-input"]),
    ]
    if args.only:jobs=[job for job in jobs if job[0]==args.only]
    if args.plan:
        print(json.dumps(jobs,ensure_ascii=False,indent=2));return
    STATE.mkdir(parents=True,exist_ok=True)
    # OS releases this lock if the process exits, including after a crash.
    lock=(STATE/"run.lock").open("a+b")
    lock.seek(0);lock.write(b"0");lock.flush();lock.seek(0)
    try:
        if os.name=="nt":
            import msvcrt
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError:
        print("Another scheduled tick is active");return
    path=STATE/"state.json"
    try:state=json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:state={}
    failures=[]
    for facility,requirements,interval,extra in jobs:
        key=facility+(":"+extra[1] if facility=="gangnam-2" else "")
        previous=state.get(key,{})
        bucket=int(time.time()//interval)
        prior_bucket=previous.get("last_bucket",int(previous.get("last_success",0)//interval))
        if not args.force and prior_bucket==bucket:continue
        cmd=[uv,"run","--python","3.13","--with-requirements",requirements,
             "python","scripts/publish_models.py","--facility",facility,
             "--project-ref",args.project_ref,*extra]
        if args.publish:cmd.append("--publish")
        logfile=STATE/(key.replace(":","-")+".log")
        started=time.time()
        with logfile.open("w",encoding="utf-8") as stream:
            try:
                result=subprocess.run(cmd,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,timeout=2100,env={**os.environ,"PYTHONUTF8":"1","PYTHONIOENCODING":"utf-8"})
                code=result.returncode
            except subprocess.TimeoutExpired:code=124
        entry={**previous,"attempted_at":datetime.now(SEOUL).isoformat(),"exit_code":code,"log":str(logfile)}
        if code==0:
            if args.publish:
                entry["last_success"]=time.time()
                entry["last_bucket"]=bucket
            entry["status"]="published" if args.publish else "prepared"
        else:
            text=logfile.read_text(encoding="utf-8",errors="replace")
            blocked=facility=="yeouido-5" and ("실제 동일 시간대" in text or "운영 시간 밖" in text or "명절·연휴는 모델" in text)
            entry["status"]="blocked_missing_input_or_unsupported_time" if blocked else "failed"
            if not blocked:failures.append(key)
        state[key]=entry
        temporary=path.with_suffix(".tmp")
        temporary.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding="utf-8")
        temporary.replace(path)
        print(key,entry["status"],"seconds",round(time.time()-started),flush=True)
    lock.close()
    if failures:raise SystemExit(1)

if __name__=="__main__":main()
