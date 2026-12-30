<!--
작업일 - 2026년 12월 29일 화요일
작업자 - 양태건
적용 대상 - 관리자 평일·주말공휴일 통합
설명 - 독립 모델 폴더와 관리자 통합 서버의 실행·설치를 안내합니다.
-->

# 관리자 2호선 배포

| 구분 | 독립 폴더 | 단독 기본 포트 | 통합 서버 API 경로 |
| --- | --- | --- | --- |
| 평일 | `평일/` | 8013 | `/api/gangnam-2/weekday` |
| 주말·공휴일 | `주말공휴일/` | 8014 | `/api/gangnam-2/weekend` |

두 모델을 한 서버에 연결한 관리자 통합 서버는 기존 설정에 따라 기본 8002를 사용합니다.

```bash
git lfs install
git lfs pull
cd staion_subway_parking
python -m pip install -r requirements_integrated.txt
python main.py
```

`http://127.0.0.1:8002/docs`에서 요청을 확인할 수 있습니다. 실제 실행 시 PORT가 설정되어 있으면 해당 값을 따릅니다. 기존 사용자 서버의 8002 단독 모델이 실행 중이라면 관리자 서버를 다른 빈 포트로 실행하거나 해당 서버를 먼저 종료하세요. 이 구성 작업에서는 기존 실행 프로세스를 종료하지 않았습니다.

관리자 HTML 화면에 데이터를 표시하려면 관리자 API 주소와 `/api/gangnam-2/weekday/admin/day`, `/api/gangnam-2/weekend/admin/day`를 사용합니다. 관리자 화면의 강남역 조회에 2호선 모델과 신분당선 게시 예측 합산을 연결했습니다. 관리자 로그인 검증을 통과해야 조회하며, 실측이 없는 구간의 오차는 계산하지 않습니다. 통합 서버 첫 주소(`/`)에서 관리자 화면을 열 수 있습니다.

## GitHub Pages 전용 모드

정적 웹에서는 `view/data/gangnam-2/`의 사전 계산 결과를 읽습니다. Python 서버를 실행하지 않습니다. 내보내기는 상위 `staion_subway_parking`에서 `python -m station_2line_subway.export_static`으로 수행하며, 실행 환경과 변환·보정은 기존 모델 그대로입니다. 상세 내용은 저장소 루트의 `PAGES_DEPLOYMENT.md`를 참고하세요.
