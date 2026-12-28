"""Download daily T-Data archives via the official webpage and aggregate Yeouido Line 9 (4115).
Windows: uv run --with requests python collect_yeouido_line9.py
Sequential downloads; no personal card IDs exported.
"""
import argparse
import csv
import datetime as dt
import io
import json
import re
import sys
import time
import zipfile
from collections import Counter
from pathlib import Path

URL = "https://t-data.seoul.go.kr/dataprovide/trafficdataviewfile.do?data_id=20006"
START = dt.date(2026, 3, 14)
END = dt.date(2026, 12, 13)
CODES = {"4115"}
NAMES = {"4115": "여의도"}
ROWS_PER_DAY = len(CODES) * 24
HEADER = ["date", "station_code", "station_name", "hour", "boarding", "alighting"]
DAILY = ["date", "station_code", "station_name", "boarding", "alighting"]

def dates():
    return [(START + dt.timedelta(days=n)).isoformat() for n in range((END - START).days + 1)]

def archive_reader(z, suffix):
    name, = [n for n in z.namelist() if Path(n).name.endswith(suffix)]
    return io.TextIOWrapper(z.open(name), encoding="utf-8-sig", newline="")

def aggregate(path, expected=None):
    count = Counter()
    with zipfile.ZipFile(path) as z:
        tables = {m[1] for name in z.namelist()
                  if (m := re.search(r"KSCC_(D[A-Z])_CARD\.csv$", name))}
        missing = sorted({"DC","DD","DX","DV","DH","DO"} - tables)
        sources = sorted(tables & {"DC","DD","DX"})
        if not sources:
            raise ValueError("No passenger tables")
        with archive_reader(z, f"KSCC_{sources[0]}_CARD.csv") as stream:
            day = next(csv.DictReader(stream))["STDR_DE"]
        date = dt.datetime.strptime(day, "%Y%m%d").date().isoformat()
        if expected and date != expected:
            raise ValueError(f"Expected {expected}, got {date}")
        stations = {} if 'DV' in tables else NAMES.copy()
        if "DV" in tables:
            with archive_reader(z, "KSCC_DV_CARD.csv") as stream:
                for r in csv.DictReader(stream):
                    if r["STDR_DE"] != day:
                        raise ValueError("Station source date mismatch")
                    if r["OUT_STN_NUM"] in CODES and r["STN_KR_NM"]:
                        stations[r["OUT_STN_NUM"]] = r["STN_KR_NM"]
        if not stations.get("4115","").strip().split("(")[0].strip() == "여의도":
            raise ValueError("Station 4115 missing or inconsistent in DV")
        for kind in sources:
            print(date, "Processing", kind, flush=True)
            with archive_reader(z, f"KSCC_{kind}_CARD.csv") as stream:
                reader = csv.reader(stream)
                fields = next(reader)
                rb, rt, ab, at, pn, sd = [fields.index(n) for n in
                    ("RIDE_BSST_ID","RIDE_DTM","ALGH_BSST_ID","ALGH_DTM","PSNG_NUM","STDR_DE")]
                for r in reader:
                    if r[sd] != day:
                        raise ValueError(f"{kind} source date mismatch")
                    if r[rb] in CODES and r[rt][:8] == day:
                        count[r[rb], int(r[rt][8:10]), "boarding"] += int(r[pn])
                    if r[ab] in CODES and r[at][:8] == day:
                        count[r[ab], int(r[at][8:10]), "alighting"] += int(r[pn])
    if not count or any(not 0 <= h < 24 for c,h,k in count):
        raise ValueError("Empty or invalid station data")
    rows = [[date,c,stations[c],h,count.get((c,h,"boarding")),count.get((c,h,"alighting"))]
            for c,h in sorted({(c,h) for c,h,k in count})]
    return date, rows, missing

def write_csv(path, header, rows):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    tmp.replace(path)

def validate(day, rows):
    keys = {(str(r[1]),int(r[3])) for r in rows}
    if not rows or len(keys)!=len(rows) or any(c not in CODES or h not in range(24) for c,h in keys):
        raise ValueError(f"Invalid or duplicate keys: {day}")
    for r in rows:
        if len(r)!=6 or r[0]!=day or r[2].split('(')[0].strip() != '여의도' or all(x in ("",None) for x in r[4:]):
            raise ValueError(f"Invalid row: {day}")
        if any(int(x)<0 for x in r[4:] if x not in ("",None)):
            raise ValueError("Negative count")

def checkpoint(out, date, rows, missing=None):
    if date not in dates():
        raise ValueError(date)
    validate(date,rows)
    path = out/"checkpoints"/f"{date}.csv"
    meta = path.with_suffix(".json")
    tmp = meta.with_suffix(".part")
    tmp.write_text(json.dumps({"missing_tables":missing}),encoding="utf8")
    tmp.replace(meta)
    write_csv(path,HEADER,rows)

def read_csv(path, header):
    with path.open(encoding="utf-8-sig",newline="") as f:
        reader = csv.reader(f)
        if next(reader)!=header:
            raise ValueError(f"Bad header: {path}")
        return list(reader)

def export(out):
    hourly, daily, coverage = [], [], []
    incomplete = {}
    for day in dates():
        path = out/"checkpoints"/f"{day}.csv"
        if not path.exists():
            err = path.with_suffix(".error")
            status, missing = err.read_text(encoding="utf8").split("|") if err.exists() else ("missing","")
            coverage.append([day,status,0,missing])
            continue
        rows = read_csv(path,HEADER)
        validate(day,rows)
        hourly.extend(rows)
        totals = {}
        for d,c,name,h,b,a in rows:
            pair = totals.setdefault((d,c,name),[None,None])
            for i,v in enumerate((b,a)):
                if v!="":
                    pair[i]=(pair[i] or 0)+int(v)
        if len(totals)!=len({r[1] for r in rows}):
            raise ValueError("Inconsistent station names")
        daily.extend([*k,*v] for k,v in sorted(totals.items()))
        meta = path.with_suffix(".json")
        missing = json.loads(meta.read_text(encoding="utf8"))["missing_tables"] if meta.exists() else None
        status = "seed_unverified" if missing is None else ("partial_source" if missing else "all_tables_present")
        coverage.append([day,status,len(rows),",".join(missing or [])])
        if len(rows)!=ROWS_PER_DAY or any("" in r[4:] for r in rows):
            incomplete[day] = dict(absent_hours=ROWS_PER_DAY-len(rows),absent_stations=sorted(CODES-{r[1] for r in rows}),
                                   blank_counts=sum(r[4:].count("") for r in rows))
    hp,dp=out/"yeouido_line9_hourly.csv",out/"yeouido_line9_daily.csv"
    write_csv(hp,HEADER,hourly)
    write_csv(dp,DAILY,daily)
    write_csv(out/"coverage.csv",["date","status","hourly_rows","missing_tables"],coverage)
    if read_csv(hp,HEADER)!=hourly:
        raise ValueError("Hourly write verification failed")
    sums=Counter()
    for d,c,name,h,b,a in hourly:
        for i,v in enumerate((b,a)):
            if v!="":
                sums[d,c,i]+=int(v)
    saved=read_csv(dp,DAILY)
    if len(saved)!=len({(d,c) for d,c,i in sums}) or len({tuple(r[:2]) for r in saved})!=len(saved):
        raise ValueError("Daily key mismatch")
    for d,c,name,b,a in saved:
        if [int(v) if v else None for v in (b,a)]!=[sums.get((d,c,i)) for i in range(2)]:
            raise ValueError(f"Daily mismatch {d} {c}")
    absent=[r[0] for r in coverage if not r[2]]
    done=len(coverage)-len(absent)
    report=dict(processed=done,missing_dates=absent,hourly_rows=len(hourly),daily_rows=len(saved),
                expected_hourly=len(dates())*ROWS_PER_DAY,expected_daily=len(dates()),duplicates=0,invalid_codes=0,
                hourly_daily_match=True,operator_totals_verified=False,incomplete=incomplete,
                missing_tables={r[0]:r[3] for r in coverage if r[3]})
    tmp=out/"validation.tmp"
    tmp.write_text(json.dumps(report,indent=2),encoding="utf8")
    tmp.replace(out/"validation.json")
    print(f"Verified {done}/{len(coverage)} dates, {len(hourly)} hourly, {len(saved)} daily",flush=True)
    return done

def import_seed(out, path, coverage=None):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        if next(reader) != HEADER:
            raise ValueError("Seed must use the hourly CSV schema")
        data = {}
        for r in reader:
            data.setdefault(r[0], []).append(r)
    for day, rows in data.items():
        checkpoint(out, day, rows, coverage.get(day) if coverage else None)

def fetch(session, archive, file_id):
    temp = archive.with_suffix(".part")
    url = URL.rsplit("/", 1)[0] + "/download.do"
    with session.get(url, params={"id": file_id}, headers={"Referer": URL},
                     stream=True, timeout=(20, 120)) as response:
        response.raise_for_status()
        size = int(response.headers.get("Content-Length") or 0)
        received = 0
        with temp.open("wb") as f:
            for chunk in response.iter_content(1024 * 1024):
                received += f.write(chunk)
                if received % (32 * 1024**2) == 0 or received == size:
                    percent = f"{received / size:.1%}" if size else ""
                    print(archive.name, received // 1024**2, "MiB", percent, flush=True)
    if (size and received != size) or not zipfile.is_zipfile(temp):
        raise ValueError(f"Invalid download ({received} bytes)")
    temp.replace(archive)

def download(out, keep_raw, limit):
    import requests
    raw=out/"raw"
    raw.mkdir(exist_ok=True)
    with requests.Session() as session:
        page=session.get(URL,timeout=45)
        page.raise_for_status()
        options={}
        for fid,label,stamp in re.findall(r'<option\s+value="(\d+)">\s*(TAIMS_\d{8}_(\d{8})\.zip)',page.text):
            options[dt.datetime.strptime(stamp,"%Y%m%d").date().isoformat()]=(label,fid)
        if not options:
            raise ValueError("No downloadable options found")
        attempted=failures=0
        for idx,day in enumerate(dates(),1):
            cp=out/"checkpoints"/f"{day}.csv"
            if cp.exists():
                continue
            if limit is not None and attempted>=limit:
                break
            err=cp.with_suffix(".error")
            local=list(raw.glob("TAIMS_*_"+day.replace("-","")+".zip"))
            if not local and day not in options:
                err.write_text("not_listed|ZIP",encoding="utf8")
                print("Not listed",day,flush=True)
                continue
            attempted+=1
            archive=local[0] if local else raw/options[day][0]
            print(dt.datetime.now(),f"[{idx}/275]",day,archive.name,flush=True)
            missing=[]
            try:
                if not archive.exists():
                    fetch(session,archive,options[day][1])
                with zipfile.ZipFile(archive) as z:
                    missing=[k for k in ("DC","DD","DH","DO","DV","DX")
                             if not any(n.endswith(f"KSCC_{k}_CARD.csv") for n in z.namelist())]
                actual,rows,missing=aggregate(archive,day)
                checkpoint(out,actual,rows,missing)
            except Exception as exc:
                err.write_text("failed|"+",".join(missing),encoding="utf8")
                print("FAILED",day,repr(exc),flush=True)
                failures+=1
                export(out)
                if failures>=3 or (isinstance(exc,requests.HTTPError) and exc.response.status_code in (401,403,429)):
                    raise
                time.sleep(10)
                continue
            failures=0
            export(out)
            print("SUCCESS",day,len(rows),"missing_tables",missing,flush=True)
            if not keep_raw:
                archive.unlink()
            time.sleep(2)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("yeouido_line9_data"))
    parser.add_argument("--seed", type=Path, action="append", default=[])
    parser.add_argument("--seed-coverage", type=Path)
    parser.add_argument("--import-zip", type=Path, action="append", default=[])
    parser.add_argument("--import-dir", type=Path, action="append", default=[], help="Import saved TAIMS ZIPs from a folder without deleting them")
    parser.add_argument("--no-download", action="store_true")
    parser.add_argument("--keep-raw", action="store_true", help="Retain downloaded full-size ZIPs")
    parser.add_argument("--limit", type=int, help="Maximum new downloads this run")
    args = parser.parse_args()
    out = args.out
    (out/"checkpoints").mkdir(parents=True, exist_ok=True)
    try:
        coverage = {}
        if args.seed_coverage:
            with args.seed_coverage.open(encoding="utf-8-sig", newline="") as f:
                for row in csv.DictReader(f):
                    if row["status"] in ("all_tables_present", "partial_source"):
                        coverage[row["date"]] = [v for v in row["missing_tables"].split(",") if v]
        for seed in args.seed:
            import_seed(out, seed, coverage)
        archives = list(args.import_zip)
        for folder in args.import_dir:
            if not folder.is_dir():
                raise ValueError(f"Archive directory not found: {folder}")
            archives.extend(sorted(folder.glob("TAIMS_*.zip")))
        for archive in dict.fromkeys(archives):
            d, rows, missing = aggregate(archive)
            checkpoint(out,d,rows,missing)
            print(f"Imported {d}", flush=True)
        if export(out) < len(dates()) and not args.no_download:
            download(out,args.keep_raw,args.limit)
    except KeyboardInterrupt:
        print("Stopped. Restart with the same --out to resume.", file=sys.stderr)
    except Exception as exc:
        print(f"Stopped at error: {exc}. Check source page and restart to resume.", file=sys.stderr)
        return 1
    finally:
        export(out)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
