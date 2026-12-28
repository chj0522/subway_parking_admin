# Supabase 데이터베이스 설계

이 스키마는 새 Supabase 프로젝트용이다. 첨부 가이드의 주차·문의·오류 신고·공지 테이블과 권한 구성을 가져왔고, 철도 실측과 예측의 식별자를 노선·역 단위로 확장했다. 초기 SQL은 migrations 폴더에 있다.

## 테이블과 주요 키

| 스키마 | 테이블 | 주요 컬럼과 역할 |
|---|---|---|
| public | station_lines | id, station_id, line_code, station_code. 여의도 5호선 2527, 여의도 9호선 4115, 신분당선 강남 4307 |
| public | station_actual | station_line_id + target_at가 키. boarding, alighting, collected_at, known_at, quality, ingestion_id. 현재 채택한 관측 |
| private | station_observations | 노선·시각·수집 ID별 실측 개정 이력, known_at. 예측 시점 재현에 사용 |
| private | source_ingestions | service_date, source_name, archive_sha256, available_at, collected_at, status, 누락 승객·참조 테이블, 오류 |
| private | model_versions | model_version, model_key, artifact_uri, artifact_sha256, feature_schema, rules. basic 및 plus의 구체 버전 |
| private | forecast_runs | run_key, model_version, run_kind, forecast_origin_at, generated_at, history_cutoff_at, 대상 기간, 상태, 입력 목록 |
| public | station_prediction | run_id + station_line_id + target_at가 키. generated_at, model_version, boarding, alighting |
| public | station_publication | 노선·대상 시각별 공개 run_id. 완료한 운영 실행 중 대상 시각까지 생성된 행만 게시 가능 |
| private | forecast_evaluations | 모델 버전, 노선·역, 기간, 방향, 시각, 요일 유형, 표본수, MAPE, MAE, R², 10% 초과수, 평가 조건·증빙 위치 |
| private | scheduled_events | 행사명, 시작·종료, known_at, 출처, 이전 버전 |
| private | event_station_distances | 행사 및 노선·역별 거리 |
| public | parking_actual / parking_prediction | 주차장 ID, 10분 대상 시각, 기준 수용 대수와 잔여 대수. 예측은 생성일·버전 추가 |
| public | inquiries / bug_reports / notices | 첨부 가이드의 접수, 답변, 작성자, 공개 상태 컬럼 |

표의 private 스키마 이름은 subway_private다.

## 수집에서 앱까지

1. 원본 날짜별 수집 기록을 남기고 관측 버전을 추가한다. station_actual은 새 관측을 채택할 때 같은 노선·시각 키로 갱신한다. 승차만 또는 하차만 관측된 경우 반대 값은 NULL로 유지한다. DO는 버스 노선 참조 파일이므로 승객 테이블 누락과 분리한다.
2. 예측 실행 시 실제로 확보한 관측의 known_at이 예측 기준 시각 이하인지 확인한다. 과거 자료를 오늘 적재했다면 당시 가용시각을 확인할 수 있는 경우에만 그 시각을 기록한다. 입력 관측 버전, 행사 일정 버전, 정책과 코드 버전은 forecast_runs.input_manifest에 남긴다.
3. 앱 요청의 line·station 조합을 station_lines에 대응하고 날짜·시·승하차를 사용한다. target_at은 한국 시간 구간의 시작이다. 예를 들어 23시 구간은 한국 시간 23:00부터 다음 날 00:00까지다. 일반 공개 화면은 05~23시를 조회한다. 9호선 04시 승차는 기존 모델의 지원 예외로 별도 저장할 수 있다.
4. Python 작업이 기본과 플러스를 별도 모델 버전과 실행으로 저장한다. 같은 작업을 재시도하면 run_key와 generated_at을 유지한다. 모델 파일은 비공개 저장소에 두고 DB는 경로와 해시를 보관한다. 입력 특성은 추론 때 생성하며 원핫 컬럼마다 DB 컬럼을 만들 필요는 없다.
5. 결과가 준비되면 운영 후보 실행을 ready로 표시하고 station_publication을 트랜잭션으로 갱신한다. 현재 선택은 기본이다. 플러스 및 백테스트 이력은 백엔드에서 비교한다. 실제와 예측을 연결할 때 노선·역·시각·승하차가 같아야 한다. 예측 시점·실측 버전·평가 행 정책을 evaluation_spec에 기록한다. 프로젝트 MAPE에는 실제 인원 10명 초과 행을 쓴다.

앱은 station_latest_prediction에서 station_id와 line_code를 함께 필터링한다. 여의도 5·9호선의 합산치나 강남 통합치를 제공하려면 대상 노선이 모두 있어야 하며, 환승 중복에 대한 정의를 먼저 정한다. 현재 신분당선 강남을 2호선을 포함한 강남 합계로 표시하면 안 된다.

## 권한

교통 실측과 게시된 예측, 공개 공지는 브라우저 읽기를 허용한다. 문의·신고는 소유자와 관리자만 읽고 관리자만 답변한다. 예측 등록, 내부 모델·수집 기록은 백엔드 자격 증명으로 접근한다. 비밀 키는 서버에 둔다. 익명 로그인과 관리자 app_metadata 설정은 기존 가이드의 설정 절차를 따른다. [Supabase RLS](https://supabase.com/docs/guides/database/postgres/row-level-security) · [API 키](https://supabase.com/docs/guides/getting-started/api-keys)

로컬 PostgreSQL에서 Supabase 역할과 Auth 함수 스텁을 사용해 초기 SQL 적용, 역 3건 조회, 익명 내부 스키마·쓰기 권한 차단을 확인했다. 실제 Supabase 프로젝트의 앱 연동과 Auth 동작은 별도로 확인해야 한다.

## 팀원 5호선 예측 연동

여의도 5호선 역 ID yeouido-5와 코드는 유지한다. 팀원 모델을 별도 model_version으로 등록해 해당 역의 예측을 작성하고 게시한다. 현재 프로젝트의 모델 API 미리보기는 여의도 9호선과 신분당선 강남을 호출한다.
