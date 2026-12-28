const page = document.body.dataset.page;
const tableName={inquiries:"inquiries",bugs:"bug_reports",notices:"notices"}[page];
const records=document.querySelector("#records");
const feedback=document.querySelector("#feedback");
const filter=document.querySelector("#status-filter");
const form=document.querySelector("#notice-form");
const states={received:"접수",in_progress:"처리 중",resolved:"처리 완료"};
async function read() {
  const c=await AdminAccess;
  const {data,error}=await c.from(tableName).select("*").order("created_at",{ascending:false});
  if(error)throw error;
  return data.map(row=>({...row,createdAt:row.created_at,replyEmail:row.reply_email,status:states[row.status]}));
}
async function write(operation) {
  try {
    const c=await AdminAccess;
    const {error}=await operation(c.from(tableName));
    if(error)throw error;
    return true;
  } catch(error) {feedback.textContent=error.message;return false;}
}
function element(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}
async function render() {
  records.replaceChildren();
  let data;
  try { data = await read(); } catch(error) { records.textContent = error.message; return; }
  const visible = data.filter(item => !filter || filter.value === "all" || (item.status || "접수") === filter.value);
  if (!visible.length) records.textContent = "등록된 항목이 없습니다.";
  visible.forEach(item => {
    const card = element("details", "", "support-record");
    const summary = element("summary", "");
    summary.append(element("span", item.category || item.area || "기타", "badge"), element("strong", item.subject || item.title), element("time", new Date(item.createdAt).toLocaleString("ko-KR", {timeZone:"Asia/Seoul"})), element("span", page === "notices" ? "게시" : item.status || "접수"));
    card.append(summary);
    const body = element("div", "", "record-body");
    if (page !== "notices") body.append(element("p", "답변 이메일: " + (item.replyEmail || item.email || "미입력")));
    body.append(element("p", item.message || item.description || item.content || ""));
    if (item.steps) body.append(element("p", "재현 절차: " + item.steps));
    if (item.environment) body.append(element("p", "사용 환경: " + item.environment));
    if (page !== "notices") {
      const replyLabel = element("label", "관리자 답변");
      const reply = document.createElement("textarea"); reply.rows = 4; reply.value = item.reply || ""; reply.maxLength = 5000; replyLabel.append(reply);
      const stateLabel = element("label", "처리 상태");
      const state = document.createElement("select");
      ["접수","처리 중","처리 완료"].forEach(value => { const option=element("option",value); option.value=value; state.append(option); });
      state.value = item.status || "접수"; stateLabel.append(state);
      const button = element("button","처리 내용 저장"); button.type="button";
      button.addEventListener("click", async () => {
        const status=Object.keys(states).find(key=>states[key]===state.value);
        if(await write(query=>query.update({reply:reply.value.trim(),status,processed_at:new Date().toISOString()}).eq("id",item.id).select("id").single())){
          feedback.textContent="처리 내용이 저장되었습니다.";
          render();
        }
      });
      body.append(replyLabel,stateLabel,button);
    }
    card.append(body); records.append(card);
  });
}
form?.addEventListener("submit", async event => {
  event.preventDefault();
  const title=document.querySelector("#title").value.trim(), content=document.querySelector("#content").value.trim();
  if(!title || !content) { feedback.textContent="제목과 내용을 입력하세요."; return; }
  const item={category:document.querySelector("#category").value,title,content,published:true};
  if(await write(query=>query.insert(item))) {form.reset();feedback.textContent="공지사항이 게시되었습니다.";render();}

});
filter?.addEventListener("change", render);
document.querySelector("#refresh")?.addEventListener("click",render);
render();
