# Supabase deployment

The three map feeds run as public read-only Edge Functions. The user repository frontend calls this project through its view/connection.js configuration. No Seoul API secret is included in browser files.

Deploy from the repository root after signing into Supabase CLI.

~~~powershell
npx supabase login
npx supabase secrets set --project-ref hbvzouvjissprfzsiqtw --env-file <server-secret-file>
npx supabase functions deploy road-traffic --project-ref hbvzouvjissprfzsiqtw
npx supabase functions deploy parked-cars --project-ref hbvzouvjissprfzsiqtw
npx supabase functions deploy subway-arrivals --project-ref hbvzouvjissprfzsiqtw
~~~

Before uploading secrets, ensure backend/.env contains only secrets intended for this Supabase project. SEOUL_SUBWAY_API_KEY is required for subway arrivals. You can also set this secret in the Supabase dashboard under Edge Functions / Secrets.

GitHub Pages can serve the frontend after deployment. Road speeds refresh every 180 seconds, parking every 60 seconds, subway every 20 seconds. Functions cache successful responses in memory for the same durations. Separate function instances may each fetch upstream independently. These public endpoints consume upstream quotas, so monitor function traffic and Seoul API usage.

TOPIS and parking responses depend on the upstream website formats. Seoul API key permissions and connectivity from the deployed Supabase region must be verified after deployment.

The local FastAPI server remains available for forecasts and development, but the map feeds now use Supabase Edge Functions.

## 기상청 관측 함수

kma-weather는 배포된 기상청 시간별 관측 중계 함수입니다. Supabase Secrets에 기상청 API허브 인증키 KMA_API_KEY를 등록합니다. 지하철 인증키와 별개입니다. Python 서버는 SUPABASE_URL과 선택적 SUPABASE_PUBLISHABLE_KEY로 이 함수를 호출하며 기상청 키를 직접 보관하지 않습니다.

요청은 GET /functions/v1/kma-weather?tm=YYYYMMDDHH00 형식입니다. 서울 108 지점의 최근 48시간 정각만 조회합니다. 기온, 풍속, 관측 시각과 실제 조회 시각을 반환하며 동일 관측은 함수 인스턴스별 1시간 캐시합니다. 습도와 기상청 계절별 산식으로 계산한 feels_like, feels_like_method도 반환합니다. Python 모델은 이 값을 사용합니다. 겨울철 산출 조건 밖이나 여름철 습도 누락 시 feels_like는 관측 기온으로 대체합니다. feels_like_method는 temperature_fallback이며 feels_like_fallback_reason에 outside_winter_conditions 또는 humidity_missing을 기록합니다. 기온 자체가 유효하지 않으면 오류를 반환합니다. 이 대체 규칙은 기상청 공식 체감온도 산출값과 구분합니다.

## 단기·중기예보 함수

kma-forecast?target=YYYYMMDDHH00은 최근 발표 단기예보에서 대상 시각을 조회하고, 범위 밖은 서울 중기기온을 사용합니다. KMA_API_KEY에 단기·중기예보 API 사용 권한이 필요합니다. 중기 기온은 일 최저·최고의 중간값, 체감온도는 기온으로 대체하며 변환 방식을 응답에 기록합니다. 실제 단기·중기 응답을 배포 후 확인했습니다. API 자료의 제공 날짜 범위 밖은 오류로 반환합니다.

## Source ownership

These functions were moved from subway_parking_user to subway_parking_admin. Deploy from this admin repository root. Existing hosted endpoints and the user frontend URLs are unchanged. CLI temporary files under .temp are local state and must not be committed. Database migrations and existing forecast publishing remain under backend/supabase.
