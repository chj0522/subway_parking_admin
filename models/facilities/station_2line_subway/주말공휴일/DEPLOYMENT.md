<!--
작업일 - 2026년 12월 29일 화요일
작업자 - 양태건
적용 대상 - 주말·공휴일용 (weekend)
설명 - 관리자 저장소에서 모델과 API를 독립 실행하는 방법을 설명합니다.
-->

# 관리자 주말공휴일 독립 실행

이 폴더의 학습 모델과 추론 코드만으로 예측합니다. 사용자 저장소의 파일·서버나 원본 노트북을 읽지 않습니다.

```bash
# 이 주말공휴일 폴더에서 실행
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m app.main
```

기본 단독 실행 포트는 8014이며 `http://127.0.0.1:8014/docs`로 확인합니다.

관리자 통합 서버를 사용하려면 상위 `staion_subway_parking`에서 `python main.py`를 실행하세요. 기존 관리자 기본 포트 8002에서 `/api/gangnam-2/weekend/health`와 `/api/gangnam-2/weekend/admin/day?day=2026-12-19`를 조회합니다.

통합 서버에 필요한 라이브러리는 상위 `requirements_integrated.txt`에 기록했습니다. 환경변수 PORT가 있으면 그 설정을 우선합니다. 모델은 Git LFS로 받으며 실제 `.env` 파일과 Python 캐시는 복사하지 않습니다.
