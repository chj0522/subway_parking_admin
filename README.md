# Station & Parking 관리자 화면

**[관리자 웹사이트 바로가기](https://chj0522.github.io/subway_parking_admin/)**

## 로컬 실행

이 저장소 폴더에서 아래 명령을 실행한 뒤 `http://localhost:8081/`을 엽니다.

```bash
python -m http.server 8081
```

파일 탐색기에서 `index.html`을 직접 여는 `file://` 방식은 인증과 브라우저 모듈에 제한이 있을 수 있습니다.

## GitHub Pages와 Supabase

GitHub 저장소의 Settings → Pages에서 브랜치와 루트 경로를 선택한 후 해당 브랜치에 소스를 반영해야 사이트가 공개됩니다. 프런트엔드는 상대 경로를 사용합니다. `view/connection.js`의 Supabase 공개 키로 게시 데이터와 공지를 조회하며, 관리자 기능은 관리자 로그인과 Supabase RLS 권한이 필요합니다. 비밀 키는 프런트엔드나 Git에 저장하지 않습니다.

5호선·9호선 예측은 DB에 각각 게시된 경우에만 합산합니다. 실측 또는 예측이 없으면 미게시로 표시합니다. 실시간 도착정보와 모델 미리보기에는 별도의 API 서버가 필요하며, 실행·배포된 서버 주소를 `view/connection.js`에 설정해야 합니다. HTTPS 페이지는 HTTPS 서버 주소를 사용합니다.

## 지원 기능

문의·신고·공지는 관리자 인증 상태로 Supabase에 접근합니다. 관리자는 전체 원본 문의·신고를 조회하고 처리할 수 있습니다. 사용자 공개 목록은 이메일과 사용자 식별자를 제외한 조회용 View를 사용하며, 오류 신고는 처리 중인 항목만 표시합니다. 관리자와 작성자에 대한 원본 테이블 RLS 정책이 적용되어야 합니다.

## 강남역 2호선 정적 모델 조회

2호선은 사전 계산된 평일·주말공휴일 모델 결과를 정적 JSON으로 조회합니다. 기본 설정에서 로컬 Python 서버를 호출하지 않습니다. 2025~2027년 전체 1,095일을 포함하며 관리자 로그인·Supabase RLS는 유지됩니다. [배포 설정과 재생성 방법](PAGES_DEPLOYMENT.md)을 참고하세요. Pages가 다른 브랜치를 Source로 사용하면 이번 PR의 변경이 배포되지 않으므로 배포 브랜치를 확인해야 합니다.

## 모델 실행·게시 이전

이전한 모델과 기존 모델을 비교해 models/facilities으로 통합했습니다. 학습 모델 파일 8개는 모두 동일한 해시였으며, 5호선 기상 예보·게시 변경을 반영했습니다. 게시 명령은 [scripts/publish_models.py](scripts/publish_models.py)에 있습니다. 비교 기록과 과거 정적 결과는 실행 폴더에서 제거했습니다.


## Supabase 함수 관리

실시간 지도·기상 조회 함수와 배포 설정을 사용자 저장소에서 [supabase](supabase/README.md)로 이전했습니다. 함수 수정과 배포는 관리자 저장소 루트에서 실행합니다. 기존 backend/supabase의 DB 마이그레이션·예측 게시 코드는 별도로 유지합니다.


## 모델 실행·DB 게시

관리자 저장소 루트에서 모델별 의존성을 설치한 Python 환경으로 실행합니다. 기본 실행은 SQL을 생성하고 --publish를 붙이면 DB에 기록합니다.

~~~powershell
python scripts/publish_models.py --facility parking-1
python scripts/publish_models.py --facility parking-3
python scripts/publish_models.py --facility gangnam-2 --day YYYY-MM-DD
python scripts/publish_models.py --facility yeouido-5 --input actual-input.json
python scripts/publish_models.py --facility parking-1 --publish
~~~

게시에는 psql과 PGHOST, PGPORT, PGDATABASE, PGUSER 및 PGPASSWORD 또는 .pgpass 설정이 필요합니다. SQL은 실행 시 output/predictions에 생성됩니다. 5호선은 실제 승하차 이력이 필요합니다. 9호선·신분당선은 기존 backend/supabase/forecast 경로를 사용합니다. 자동 실행 스케줄은 별도로 설정해야 합니다.
## 통합된 관리자 모델 구조

모든 모델은 models/ 아래에서 관리합니다. 시설별 모델은 models/facilities, 기존 Plus 계보는 models/plus에 있습니다. 공통 명령은 scripts/publish_models.py이며 plus 옵션으로 9호선·신분당선을 함께 생성합니다. 상세 구조와 설정은 [모델 안내](models/README.md)를 참고합니다. 기존 backend/models와 모델용 구 staion_subway_parking 경로, model_runtime은 더 이상 사용하지 않습니다.

## 운영 검증 및 자동 실행

주차장·2호선·9호선·신분당선의 실제 추론과 DB 게시를 확인했습니다. 5호선은 로컬 모델 추론을 확인했으나 실제 이력이 없어 운영 게시가 차단됩니다. 현재 PC에 Windows 작업 StationParkingForecasts를 등록하고 실제 예약 작업의 DB 갱신 및 정상 종료를 검증했습니다. 이 PC가 켜져 있고 사용자가 로그인한 동안 동작하며 클라우드 예약 작업은 아닙니다. 자세한 결과는 [모델 검증 기록](docs/MODEL_VALIDATION.md)을 참고하세요.
