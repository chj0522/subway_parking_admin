# Station & Parking 관리자 화면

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

문의·신고·공지는 관리자 인증 상태로 Supabase에 접근합니다. 사용자에게 공개하는 문의·신고 목록은 DB의 `public_inquiries`, `public_in_progress_bugs` 뷰가 필요하며, DB 설정 전에는 목록 조회가 동작하지 않습니다. DB 변경 전 공개 범위와 개인정보 정책을 검토하세요.
