# 관리자 5호선 독립 배포

관리자 저장소에 포함된 학습 모델과 FastAPI를 독립적으로 실행한다. 사용자 저장소의 Python 파일이나 서버 주소에 의존하지 않는다.

## 로컬 실행

상위 staion_subway_parking/ 폴더에서 실행한다.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

관리자 프런트엔드 주소는 `Admin/view/connection.js`에서 설정한다. 기본값은 로컬 백엔드 8002번이다.

## 정적 프런트엔드와 API 서버 배포

1. 관리자 저장소의 index.html 및 view/를 정적 호스팅에 배포한다.
2. 상위 staion_subway_parking/ 디렉터리를 Python 서비스에 배포한다. 실행 명령은 `uvicorn main:app --host 0.0.0.0 --port $PORT`이며 호스팅의 포트 설정을 따른다.
3. API 서버의 HTTPS 주소를 view/connection.js의 yeouidoApiUrl로 설정한다.
4. API 서버 환경변수 FRONTEND_ORIGINS에 관리자 정적 웹사이트의 실제 출처를 설정한다. 여러 출처는 쉼표로 구분한다.
5. .env.example을 참고해 Supabase 및 서울시 실시간 지하철 API 키를 서버에 설정한다. .env는 정적 호스팅 대상 및 Git에서 제외한다.
6. /health 및 /api/yeouido/admin/day?day=YYYY-MM-DD 응답을 확인한 후 관리자 화면을 연다.

실제 운영 모델의 입력 데이터가 없는 시간에는 가상 입력을 사용한 모델 테스트 결과가 명시되며 실측 오차에는 포함되지 않는다.

## 통합 실행

상위 `staion_subway_parking/` 디렉터리에서 `python main.py`를 실행합니다. 기본 포트는 8002입니다.
