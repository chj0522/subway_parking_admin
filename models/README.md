# 관리자 모델

관리자만 모델을 실행하고 DB에 게시합니다. 사용자 웹은 게시된 예측을 조회합니다.

## 디렉터리

- facilities/ — 제1·3주차장, 강남 2호선, 여의도 5호선 모델과 Python API
- plus/ — 기존 9호선·신분당선 생성기가 참조하는 모델·실험 계보
- ../scripts/publish_models.py — 모든 운영 모델의 공통 실행·게시 명령
- ../backend/supabase/ — DB 마이그레이션과 지하철 게시 SQL 생성 구현
- ../supabase/functions/ — 실시간 도로·주차·열차·기상 조회 함수

기존 backend/models 및 staion_subway_parking은 이 폴더로 통합했고 model_runtime은 제거했습니다. 모델 파일 18개의 이동 전후 해시를 확인했습니다. plus 안의 날짜별 자료는 상호 참조가 있어 함께 보존했으며 모든 실험 사본을 운영 모델로 선택하는 것은 아닙니다. 현재 Plus 생성기는 2026-12-28 평가 코드와 그 코드가 참조하는 2026-12-22 학습 코드를 사용합니다.

## 실행 및 게시

관리자 저장소 루트에서 모델별 의존성을 설치한 환경으로 실행합니다.

~~~powershell
python scripts/publish_models.py --facility parking-1
python scripts/publish_models.py --facility parking-3
python scripts/publish_models.py --facility gangnam-2 --day YYYY-MM-DD
python scripts/publish_models.py --facility yeouido-5 --input actual-input.json
python scripts/publish_models.py --facility plus
~~~

plus는 여의도 9호선과 강남 신분당선을 함께 생성합니다. 기본 실행은 output/predictions에 SQL을 저장합니다. --publish를 붙이면 psql로 기록합니다. 서버에 PGHOST, PGPORT, PGDATABASE, PGUSER 및 PGPASSWORD 또는 .pgpass를 설정하며 SSL 기본값은 require입니다. 인증정보를 프론트엔드에 넣지 않습니다.

5호선은 실제 이력이 필요합니다. 주차는 실측이 오래됐으면 게시를 중단합니다. 예측이 부족하면 DB에 임의 값을 쓰지 않습니다. 현재 PC의 Windows 예약 작업을 등록했습니다. 아래 자동 실행 절을 참고하세요.

## 관리자 API 서버

~~~powershell
python models/facilities/main.py
~~~

기본 관리자 포트 8002와 기존 API 라우트를 유지합니다. 환경변수 파일은 models/facilities/.env를 사용합니다. 5호선 날씨 자동 입력은 Supabase 기상 함수를 호출합니다.

모델별 requirements가 다르므로 해당 모델의 환경을 준비해야 합니다. 이번 경로 정리에서는 모델 재학습이나 운영 DB 쓰기를 수행하지 않았으며, 실제 추론·게시 검증 결과는 [검증 기록](../docs/MODEL_VALIDATION.md)을 참고하세요.

## 자동 실행 및 검증

Windows 작업 스케줄러 StationParkingForecasts가 이 PC의 로그인 사용자로 10분마다 scripts/scheduled_forecasts.ps1을 실행합니다. 해당 PowerShell 스크립트는 scripts/run_forecasts.py로 모델별 의존성을 분리해 실행합니다. 이 PC가 켜져 있고 해당 사용자가 로그인한 상태이며 네트워크가 연결돼야 합니다. GitHub Pages나 Supabase에서 Python 모델을 자동 실행하는 설정은 아닙니다.

기본 실행 정책은 다음과 같습니다.

- 제1·3주차장 예측은 10분마다 갱신합니다.
- 강남 2호선은 오늘·내일 예측을 날짜별 하루 한 번 게시합니다.
- 9호선·신분당선 Plus는 6시간마다 갱신합니다.
- 5호선은 다음 정각을 대상으로 실제 동일 시간대 이력이 있는지 10분마다 확인합니다. 이력 누락, 미지원 시각·명절에는 게시하지 않고 차단 사유를 남깁니다.

실행 상태는 output/scheduler/state.json과 모델별 로그에 남습니다. 파일 잠금과 스케줄러 IgnoreNew 정책으로 중복 실행을 막습니다. 성공한 작업만 마지막 게시 시각을 갱신하며 실패 작업은 다음 주기에 재시도합니다.

~~~powershell
uv run --python 3.13 python scripts/run_forecasts.py --project-ref hbvzouvjissprfzsiqtw --plan
uv run --python 3.13 python scripts/run_forecasts.py --project-ref hbvzouvjissprfzsiqtw --publish
Get-ScheduledTaskInfo -TaskName StationParkingForecasts
~~~

DB 게시는 psql 환경변수 방식 또는 --project-ref에 지정한 Supabase CLI 로그인 방식으로 실행합니다. Supabase CLI 쓰기 권한이 필요합니다. Windows 예약 작업도 동일 사용자 로그인 정보를 사용합니다. 운영 서버로 이전하면 작업 등록과 자격증명을 해당 서버에 다시 설정해야 합니다.
