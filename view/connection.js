// 별도 API 서버를 배포하거나 실행할 때만 주소를 설정하세요.
window.TRANSIT_CONFIG = {
  supabaseUrl: "https://hbvzouvjissprfzsiqtw.supabase.co",
  supabasePublishableKey: "sb_publishable_hnMSiKYox1x5ZFuh8VoIWQ_yOkYP_LB",
  modelApiUrl: "http://127.0.0.1:8000",
  yeouidoApiUrl: window.location.pathname.startsWith("/web/") ? window.location.origin : "http://127.0.0.1:8002",
  gangnamApiUrl: window.location.pathname.startsWith("/web/") ? window.location.origin : "http://127.0.0.1:8002",
  captchaSiteKey: "",
};
