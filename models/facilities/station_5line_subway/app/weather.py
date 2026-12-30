"""KMA hourly surface observations for the line 5 model."""
import json
import math
import os
import threading
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

SEOUL = ZoneInfo("Asia/Seoul")
LOCK = threading.Lock()


def parse_observation(text, stamp, station):
    """Parse the named KMA columns rather than assuming fixed column positions."""
    header = None
    for line in text.splitlines():
        words = line.lstrip("# ").split()
        if "YYMMDDHHMI" in words and "STN" in words:
            header = words
            continue
        if line.startswith("#") or not words or header is None:
            continue
        row = dict(zip(header, words))
        if row.get("YYMMDDHHMI") != stamp or row.get("STN") != station:
            continue
        temperature, wind = float(row["TA"]), float(row["WS"])
        if not (-60 <= temperature <= 60 and 0 <= wind <= 100):
            raise ValueError("기상청 기온 또는 풍속 결측값입니다.")
        return temperature, wind
    raise ValueError("요청한 정각의 기상청 관측 자료가 없습니다.")


def get_weather(target, issued):
    """Return only readings actually collected no later than the issue time."""
    observation = target - timedelta(hours=1)
    stamp = observation.strftime("%Y%m%d%H%M")
    station = os.getenv("KMA_STATION_ID", "108")
    cache = Path(os.getenv("LINE5_WEATHER_CACHE", Path(__file__).resolve().parent.parent / "cache" / "weather"))
    path = cache / (station + "-kma-seasonal-v2-" + stamp + ".json")
    with LOCK:
        if path.exists():
            row = json.loads(path.read_text(encoding="utf-8"))
            available = datetime.fromisoformat(row["available_at"])
            if issued is None or available <= issued:
                return row
            raise ValueError("저장된 관측은 요청 발행 시각 이후에 수집됐습니다.")
        now = datetime.now(SEOUL)
        if issued is not None and now > issued:
            raise ValueError("과거 발행 시각에는 새 관측을 소급 입력할 수 없습니다. 수집된 weather를 전달하세요.")
        base = os.getenv("SUPABASE_URL", "").rstrip("/")
        if not base.startswith("https://"):
            raise ValueError("SUPABASE_URL 설정이 필요합니다.")
        headers = {}
        public_key = os.getenv("SUPABASE_PUBLISHABLE_KEY", "").strip()
        if public_key:
            headers["apikey"] = public_key
        try:
            url = base + "/functions/v1/kma-weather?" + urlencode({"tm": stamp})
            with urlopen(Request(url, headers=headers), timeout=12) as response:
                observed = json.load(response)
            temperature = float(observed["temperature"])
            wind = float(observed["wind_speed"])
            collected = datetime.fromisoformat(observed["available_at"].replace("Z", "+00:00"))
            observed_at = datetime.fromisoformat(observed["observation_time"].replace("Z", "+00:00"))
            if observed_at != observation or not (-60 <= temperature <= 60 and 0 <= wind <= 100):
                raise ValueError()
        except Exception:
            raise ValueError("Supabase 기상 관측 조회에 실패했습니다. 함수 배포와 KMA_API_KEY 설정을 확인하세요.") from None
        feels = observed.get("feels_like")
        if not isinstance(feels, (int, float)) or not math.isfinite(feels):
            raise ValueError("기상청 함수의 체감온도 응답이 유효하지 않습니다. 함수 배포 상태를 확인하세요.")
        row = {"observation_time": observation.isoformat(), "available_at": collected.isoformat(),
               "temperature": temperature, "feels_like": round(feels, 2),
               "feels_like_method": observed.get("feels_like_method"),
               "feels_like_fallback_reason": observed.get("feels_like_fallback_reason")}
        cache.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(row), encoding="utf-8")
        if issued is not None and collected > issued:
            raise ValueError("관측을 수집했습니다. 발행 시각을 현재 시각으로 갱신해 다시 요청하세요.")
        return row


def get_forecast(target, issued=None):
    """Future target weather from KMA short-range, then mid-range forecasts."""
    base = os.getenv("SUPABASE_URL", "").rstrip("/")
    if not base.startswith("https://"):
        raise ValueError("SUPABASE_URL 설정이 필요합니다.")
    headers = {}
    if os.getenv("SUPABASE_PUBLISHABLE_KEY"):
        headers["apikey"] = os.environ["SUPABASE_PUBLISHABLE_KEY"]
    query = urlencode({"target": target.strftime("%Y%m%d%H%M")})
    try:
        with urlopen(Request(base + "/functions/v1/kma-forecast?" + query, headers=headers), timeout=45) as response:
            row = json.load(response)
        available = datetime.fromisoformat(row["available_at"].replace("Z", "+00:00"))
        valid = datetime.fromisoformat(row["valid_time"].replace("Z", "+00:00"))
        if valid != target or (issued is not None and available > issued):
            raise ValueError()
        if not all(isinstance(row[k], (int, float)) and math.isfinite(row[k]) for k in ("temperature", "feels_like")):
            raise ValueError()
        return {"observation_time": valid, "available_at": available,
                "temperature": row["temperature"], "feels_like": row["feels_like"],
                "source": row["source"], "temperature_method": row["temperature_method"],
                "feels_like_method": row["feels_like_method"]}
    except Exception:
        raise ValueError("기상청 예보 조회 또는 시각 검증에 실패했습니다. 함수 권한과 발행 시각을 확인하세요.") from None
