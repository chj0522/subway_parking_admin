# 관리자용 모델 및 DB 작업

이 디렉터리는 Supabase 마이그레이션과 운영 예측 생성·게시의 실행 기준이다. 프런트 배포와 분리해 Python 작업 환경에서 실행한다.

1. 신규 프로젝트는 supabase/migrations의 스키마를 먼저 적용한다.
2. 최초 1회 supabase/imports/plus_9호선_신분당선.sql을 SQL Editor에서 실행한다.
3. 이 디렉터리에서 Python 의존성을 설치하고 python -X utf8 supabase/forecast/generate_plus.py로 두 역의 새 예측을 만든다.
4. 생성된 supabase/forecast/output/publish_plus.sql을 관리자 SQL Editor로 적용하거나 서버 DB 접속 설정 후 publish.py로 실행한다.

예측기는 과거 집계 스냅샷과 최신 수집 체크포인트를 사용한다. 출력과 인증 설정은 Git에 포함하지 않는다. 5호선 역 등록은 팀원용으로 유지하며 이 배치의 생성·게시 대상은 9호선 여의도와 신분당선 강남이다. 기존 개발용 FastAPI 서버는 프로젝트 작업 폴더에 유지된다.
