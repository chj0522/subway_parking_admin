# 관리자용 모델 및 DB 작업

이 디렉터리는 Supabase 마이그레이션과 운영 예측 생성·게시의 실행 기준이다. 프런트 배포와 분리해 Python 작업 환경에서 실행한다.

1. 신규 프로젝트는 supabase/migrations의 스키마를 먼저 적용한다.
2. 최초 1회 supabase/imports/plus_9호선_신분당선.sql을 SQL Editor에서 실행한다.
3. 이 디렉터리에서 Python 의존성을 설치하고 python -X utf8 supabase/forecast/generate_plus.py로 두 역의 새 예측을 만든다.
4. 생성된 supabase/forecast/output/publish_plus.sql을 관리자 SQL Editor로 적용하거나 서버 DB 접속 설정 후 publish.py로 실행한다.

예측기는 과거 집계 스냅샷과 최신 수집 체크포인트를 사용한다. 출력과 인증 설정은 Git에 포함하지 않는다. 5호선 역 등록은 팀원용으로 유지하며 이 배치의 생성·게시 대상은 9호선 여의도와 신분당선 강남이다. 기존 개발용 FastAPI 서버는 프로젝트 작업 폴더에 유지된다.


## 문의·오류 신고·공지사항 API

- `inquiries/router.py`: 문의 조회 및 답변·상태 처리
- `bug_reports/router.py`: 오류 신고 조회 및 답변·상태 처리
- `notices/router.py`: 관리자 공지 조회 및 게시
- `support_db.py`: Supabase 요청 및 인증 확인
- `support_schemas.py`: 요청 입력 검증

상위 `staion_subway_parking/`의 `main.py`를 실행하면 5호선 서버와 지원 기능 라우터가 같은 프로세스에서 동작합니다. 8002번 포트를 기본으로 사용합니다. 기존 Supabase 인증 토큰을 전달하여 RLS를 적용합니다. 공개 키 및 URL은 기존 서버 환경변수를 사용하며 관리자 계정은 Supabase Auth에 연결됩니다. 정적 배포 시 `view/connection.js`의 API 주소 및 서버 CORS 출처를 설정합니다.


여의도역 5호선의 과거 참조 기반 예측은 `staion_subway_parking/station_5line_subway`의 `python -m app.export_estimates --days 7 --publish` 명령으로 생성·게시한다. User와 Admin은 Supabase의 `yeouido_line5_estimates`를 공개 조회하며 운영 게시 예측이 존재하면 우선 사용한다.
