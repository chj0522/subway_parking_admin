# 작업자 : 최현준
# 작업일 : 2026-12-30

"""Export 5호선 model estimates using a dated, frozen historical reference."""
import argparse
import csv
from datetime import date, datetime, timedelta
import json
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace
from urllib.request import Request, urlopen

from .main import MODEL_DIR, SEOUL, day_type, estimate_with_reference
from .publisher import model_signature, sql_literal


def read_reference():
    observations = {}
    with (MODEL_DIR / "ridership_reference.csv").open(encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            stamp = datetime.fromisoformat(row["date"]).replace(tzinfo=SEOUL, hour=int(row["hour"]))
            observations[stamp] = {
                direction: float(row[direction]) if row[direction] else float("nan")
                for direction in ("boarding", "alighting")
            }
    return observations


def reference_anchor(target, last_date):
    """Use the most recent same-weekday anchor whose prior week is in the snapshot."""
    anchor = target
    while anchor.date() - timedelta(days=1) > last_date:
        anchor -= timedelta(days=7)
    return anchor


def public_config():
    config = (Path(__file__).resolve().parents[4] / "view" / "connection.js").read_text(encoding="utf-8")
    url = os.getenv("SUPABASE_URL") or re.search(r'supabaseUrl:\s*"([^"]+)"', config)[1]
    key = os.getenv("SUPABASE_PUBLISHABLE_KEY") or re.search(r'supabasePublishableKey:\s*"([^"]+)"', config)[1]
    return url.rstrip("/"), key


def read_weather():
    url, key = public_config()
    request = Request(url + "/functions/v1/yeouido-weather", headers={"apikey": key})
    with urlopen(request, timeout=20) as response:
        payload = json.load(response)
    weather = {}
    for row in payload["hours"]:
        temperature = float(row["temperature"])
        feels_like = float(row["feels_like"])
        if math.isfinite(temperature) and math.isfinite(feels_like):
            weather[datetime.fromisoformat(row["time"]).astimezone(SEOUL)] = SimpleNamespace(
                temperature=temperature, feels_like=feels_like
            )
    if not weather:
        raise ValueError("Supabase 기상 API 응답에 유효한 시간별 기상값이 없습니다.")
    return payload, weather


def publication_sql(payload):
    """Publish a complete reference estimate batch with one atomic upsert."""
    signature = model_signature()
    rows = []
    for row in payload["rows"]:
        if row["station_line_id"] != "yeouido-5":
            raise ValueError("5호선 예측만 게시할 수 있습니다.")
        values = {
            **row,
            "generated_at": payload["generated_at"],
            "model_version": "yeouido-5-reference-" + signature[:12],
            "reference_from": payload["reference_from"],
            "reference_through": payload["reference_through"],
            "weather_source": payload["weather"] if "weather_time" in row else None,
            "weather_fetched_at": payload["weather_fetched_at"] if "weather_time" in row else None,
        }
        rows.append(values)
    packed = sql_literal(json.dumps(rows, ensure_ascii=False, separators=(",", ":"), allow_nan=False))
    return f"""insert into public.yeouido_line5_estimates
  (target_at, station_line_id, generated_at, model_version, reference_anchor,
   reference_from, reference_through, boarding, alighting, weather_time,
   temperature, feels_like, weather_source, weather_fetched_at)
select target_at, station_line_id, generated_at, model_version, reference_anchor,
       reference_from, reference_through, boarding, alighting, weather_time,
       temperature, feels_like, weather_source, weather_fetched_at
from jsonb_to_recordset({packed}::jsonb) as r(
  target_at timestamptz, station_line_id text, generated_at timestamptz, model_version text,
  reference_anchor timestamptz, reference_from date, reference_through date,
  boarding integer, alighting integer, weather_time timestamptz, temperature double precision,
  feels_like double precision, weather_source text, weather_fetched_at timestamptz)
on conflict (target_at) do update set
  generated_at=excluded.generated_at, model_version=excluded.model_version,
  reference_anchor=excluded.reference_anchor, reference_from=excluded.reference_from,
  reference_through=excluded.reference_through, boarding=excluded.boarding,
  alighting=excluded.alighting, weather_time=excluded.weather_time,
  temperature=excluded.temperature, feels_like=excluded.feels_like,
  weather_source=excluded.weather_source, weather_fetched_at=excluded.weather_fetched_at
where excluded.generated_at > yeouido_line5_estimates.generated_at;
"""


def publish_sql(sql, output):
    if os.environ.get("PGHOST"):
        subprocess.run(["psql", "-w", "-v", "ON_ERROR_STOP=1", "-f", str(output)], check=True,
                       env={**os.environ, "PGSSLMODE": os.environ.get("PGSSLMODE", "require")})
        return
    url, _ = public_config()
    match = re.fullmatch(r"https://([a-z0-9]+)\.supabase\.co", url)
    if not match:
        raise ValueError("Supabase 프로젝트 URL 또는 PGHOST 설정을 확인하세요.")
    with tempfile.TemporaryDirectory(prefix="line5-publish-") as workdir:
        subprocess.run(["npx", "--yes", "supabase", "db", "query", "--remote=" + match[1],
                        "--yes", "--file", str(output), "--workdir", workdir], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--start-date", type=date.fromisoformat)
    parser.add_argument("--publish", action="store_true", help="Admin DB 권한으로 참조 예측 게시")
    args = parser.parse_args()
    if args.days < 1:
        parser.error("--days must be positive")
    generated = datetime.now(SEOUL)
    start = datetime.combine(args.start_date or generated.date(), datetime.min.time(), SEOUL)
    observations = read_reference()
    first_date, last_date = min(observations).date(), max(observations).date()
    weather_payload, weather_by_time = read_weather()
    rows = []
    for day in range(args.days):
        for hour in range(6, 24):
            target = start + timedelta(days=day, hours=hour)
            anchor = reference_anchor(target, last_date)
            if anchor.date() - timedelta(days=7) < first_date:
                raise ValueError("예측에 사용할 과거 7일 참조 이력이 부족합니다.")
            weather = None
            weather_metadata = {}
            if day_type(target.date())[0] == "주말·기타 공휴일":
                weather_time = target - timedelta(hours=1)
                weather = weather_by_time.get(weather_time)
                if weather is None:
                    raise ValueError(f"{weather_time.isoformat()} 기온·체감온도 예보가 없습니다.")
                weather_metadata = {"weather_time": weather_time.isoformat(),
                                    "temperature": weather.temperature, "feels_like": weather.feels_like}
            prediction = estimate_with_reference(target, observations, anchor, weather)
            if prediction is not None:
                rows.append({"station_line_id": "yeouido-5", "target_at": target.isoformat(),
                             "reference_anchor": anchor.isoformat(), **weather_metadata, **prediction})
    output = Path(__file__).resolve().parents[4] / "output" / "line5-reference"
    output.mkdir(parents=True, exist_ok=True)
    payload = {"generated_at": generated.isoformat(), "source": "trained_model_historical_reference",
               "reference_from": first_date.isoformat(), "reference_through": last_date.isoformat(),
               "weather": weather_payload["source"], "weather_fetched_at": weather_payload["fetched_at"], "rows": rows}
    (output / "latest.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sql = publication_sql(payload)
    sql_path = output / "publish_line5_estimates.sql"
    sql_path.write_text(sql, encoding="utf-8")
    if args.publish:
        publish_sql(sql, sql_path)
    print(f"{len(rows)} estimates exported to {output}")


if __name__ == "__main__":
    main()
