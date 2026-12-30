// 관리자 세션과 DB의 관리자 RLS 정책으로 접근을 제어합니다.
window.SupportAPI = {
  async request(path, {client, method = "GET", body} = {}) {
    if (!client) throw new Error("관리자 로그인이 필요합니다.");
    const [table, id, extra] = path.split("/");
    if (extra || !["inquiries", "bug_reports", "notices"].includes(table)) throw new Error("지원하지 않는 요청입니다.");
    const {data: auth, error: authError} = await client.auth.getUser();
    if (authError || auth.user?.app_metadata?.role !== "admin") throw new Error("관리자 권한이 필요합니다.");
    if (method === "GET" && !id) {
      let all = [], offset = 0;
      while (true) {
        const {data, error} = await client.from(table).select("*").order("created_at", {ascending:false}).order("id", {ascending:false}).range(offset, offset + 99);
        if (error) throw new Error("목록 조회 실패: " + error.message);
        all.push(...data);
        if (data.length < 100) return all;
        offset += data.length;
      }
    }
    if (method === "POST" && table === "notices" && !id) {
      const {data, error} = await client.from(table).insert({...body, author_id: auth.user.id}).select().single();
      if (error) throw new Error("공지 등록 실패: " + error.message);
      return data;
    }
    if (method === "PATCH" && id && ["inquiries", "bug_reports"].includes(table)) {
      const payload = {status:body.status, reply:body.reply, processed_at:new Date().toISOString()};
      const {data, error} = await client.from(table).update(payload).eq("id", id).select().single();
      if (error) throw new Error("처리 내용 저장 실패: " + error.message);
      return data;
    }
    throw new Error("지원하지 않는 요청입니다.");
  }
};
