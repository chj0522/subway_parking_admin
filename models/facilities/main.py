# 작업일 - 2026년 12월 29일 화요일
# 작업자 - 양태건
# 적용 대상 - 관리자 강남역 2호선 평일·주말공휴일 통합 연결
# 설명 - 날짜 유형별 예측 API를 기존 관리자 서버 구성에 등록합니다.

# 작업자 : 최현준
# 작업일 : 2026-12-29

"""Admin 교통 예측 통합 FastAPI 서버 진입점.

각 시설별 API 라우터를 한 프로세스에 연결합니다.
실행: python main.py
"""
import os
import sys
from pathlib import Path
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from api_settings import load_settings, origins, server_port

load_settings()
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from station_5line_subway.app.main import model_router as yeouido_5_router
from station_5line_subway.app.frontend import router as yeouido_router
from station_2line_subway.평일.app.main import model_router as gangnam_2_weekday_router
from station_2line_subway.평일.app.frontend import router as gangnam_2_weekday_frontend
from station_2line_subway.주말공휴일.app.main import model_router as gangnam_2_weekend_router
from station_2line_subway.주말공휴일.app.frontend import router as gangnam_2_weekend_frontend
from backend.inquiries.router import router as inquiries_router
from backend.bug_reports.router import router as bug_reports_router
from backend.notices.router import router as notices_router
# 한강공원 주차장 예측 관리자 조회 (신현진, 2026-12-30)
from backend.parking.router import router as parking_router

app = FastAPI(title="Admin 교통 예측 API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins(),
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Content-Type", "Authorization"],
)

app.include_router(yeouido_5_router, prefix="/api/yeouido-5", tags=["여의도역 5호선"])
# 기존 프런트엔드의 여의도역 조회 주소 유지
app.include_router(yeouido_router, tags=["여의도역 5·9호선"])
# 모델 예측과 관리자 화면 조회를 날짜 유형별 경로로 분리해 등록합니다.
app.include_router(gangnam_2_weekday_router, prefix="/api/gangnam-2/weekday", tags=["강남역 2호선 평일"])
app.include_router(gangnam_2_weekday_frontend, tags=["강남역 2호선 평일"])
app.include_router(gangnam_2_weekend_router, prefix="/api/gangnam-2/weekend", tags=["강남역 2호선 주말·공휴일"])
app.include_router(gangnam_2_weekend_frontend, tags=["강남역 2호선 주말·공휴일"])
app.include_router(inquiries_router)
app.include_router(bug_reports_router)
app.include_router(notices_router)
# 한강공원 1·3주차장 예측 조회 주소를 등록합니다. (신현진, 2026-12-30)
app.include_router(parking_router)


# 화면 파일만 제공하며 데이터 조회 전의 관리자 로그인 검사는 그대로 유지합니다.
app.mount("/web", StaticFiles(directory=Path(__file__).resolve().parents[2] / "view", html=True), name="web")


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/web/station.html?target=0")


@app.get("/health", tags=["서버 상태"])
def health():
    return {"status": "ok", "service": "Admin", "facilities": [
    {"id": "yeouido-5", "name": "여의도역 5호선", "status": "ready"},
    {"id": "gangnam-2", "name": "강남역 2호선", "status": "ready",
     "day_types": ["평일", "주말·공휴일"],
     "endpoints": {"weekday": "/api/gangnam-2/weekday", "weekend": "/api/gangnam-2/weekend"}},
    ]}


if __name__ == "__main__":
    uvicorn.run(app, host=os.getenv("HOST", "127.0.0.1"), port=server_port())
