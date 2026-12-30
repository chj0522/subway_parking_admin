# GitHub 예측 자동 실행

`.github/workflows/forecasts.yml`은 GitHub 실행 환경에서 추론하고 Supabase에 게시합니다.

- 주차장 1·3 및 5호선 입력 확인: 약 10분 간격
- 2호선 오늘·내일 예측: 매일 한국시간 00:12
- 9호선·신분당선 Plus: 6시간 간격
- 5호선 실제 이력이 부족하면 게시하지 않습니다.

관리자 저장소 Settings → Secrets and variables → Actions에 `SUPABASE_ACCESS_TOKEN`을 등록합니다. Supabase 계정의 개인 액세스 토큰이며 프로젝트 API 키나 service_role 키가 아닙니다. 해당 계정에 프로젝트 DB 조회·게시 권한이 필요합니다.

변경사항을 기본 브랜치에 병합하면 예약 실행이 활성화됩니다. Actions → Publish forecasts → Run workflow에서 수동 실행할 수도 있습니다. 결과와 로그는 각 실행의 Artifacts에서 확인합니다.

GitHub 예약 실행은 지연될 수 있으며 정확한 10분 주기를 보장하지 않습니다. 실행 시간은 저장소 Actions 사용량에 포함됩니다. Windows 예약 작업은 비활성 상태를 유지합니다.
