<!--
작업일 - 2026년 12월 29일 화요일
작업자 - 양태건
적용 대상 - 관리자 통합 서버
설명 - 기존 관리자 API와 강남역 날짜 유형별 예측 API의 실행 방법을 안내합니다.
-->

# Admin 통합 백엔드

기존 여의도역 5호선·문의·오류 신고·공지 API에 강남역 2호선 평일·주말공휴일 예측 API를 연결했습니다.

```bash
python -m pip install -r requirements_integrated.txt
python main.py
```

관리자 통합 서버의 기본 포트는 **8002**이며 기존 `api_settings.py`와 `.env` 설정을 따릅니다. API 문서는 `http://127.0.0.1:8002/docs`입니다. 실행 포트가 이미 사용 중이면 기존 프로세스를 확인하거나 다른 포트를 지정하세요.

| 날짜 유형 | 모델 폴더 | 예측 POST | 관리자 화면 조회 GET |
| --- | --- | --- | --- |
| 평일 | `station_2line_subway/평일` | `/api/gangnam-2/weekday/predict` | `/api/gangnam-2/weekday/admin/day?day=2026-12-30` |
| 주말·공휴일 | `station_2line_subway/주말공휴일` | `/api/gangnam-2/weekend/predict` | `/api/gangnam-2/weekend/admin/day?day=2026-12-19` |

두 모델은 각각 독립 파일로 저장되어 있고 날짜 유형이 맞지 않으면 HTTP 422를 반환합니다. 모델 파일은 Git LFS로 내려받습니다. 사용자 프로젝트의 코드나 서버를 참조하지 않습니다.

[2호선 구성·배포 안내](station_2line_subway/README.md)

기존 관리자 문의·오류 신고·공지 인증과 권한 처리는 유지했습니다. 실제 `.env`, 인증키와 캐시는 복사하지 않았습니다. 관리자 HTML에 2호선 조회와 신분당선 합산, 노선별 모델·실측 비교를 연결했습니다. 로그인 검증이 완료된 뒤에만 조회하며, 미수집 노선·실측을 0명으로 표시하지 않습니다. 웹 화면은 `http://127.0.0.1:8002/`이며 API 문서는 `/docs`입니다.

테스트:

```bash
python -m unittest discover -s tests -v
python -m unittest station_2line_subway.평일.tests.test_api station_2line_subway.주말공휴일.tests.test_api -v
```

테스트에는 각 패키지 `requirements-dev.txt`의 `httpx`가 필요합니다.

## 사용자 모델 통합 완료

이 폴더가 관리자 모델 코드의 기준 경로입니다. scripts/models/facilities 중복 사본은 비교 후 제거했습니다. DB 게시 명령과 모델별 경로는 [관리자 실행 안내](../README.md)를 참고합니다. 5호선 예보 입력은 단기·중기를 지원하도록 갱신했으며, 기존 관리자 8002 포트 및 2호선 개별 실행 포트는 유지합니다.
