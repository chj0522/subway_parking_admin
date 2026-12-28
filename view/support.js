const page = document.body.dataset.page;
const key = { inquiries: "station-parking-contact-drafts", bugs: "station-parking-bug-drafts", notices: "station-parking-notices" }[page];
const records = document.querySelector("#records");
const feedback = document.querySelector("#feedback");
const filter = document.querySelector("#status-filter");
const form = document.querySelector("#notice-form");
function read() {
  const data = JSON.parse(localStorage.getItem(key) || "[]");
  if (!Array.isArray(data)) throw new Error("Invalid data");
  return data;
}
function save(data) {
  try { localStorage.setItem(key, JSON.stringify(data)); return true; }
  catch { feedback.textContent = "저장하지 못했습니다."; return false; }
}
function element(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}
function render() {
  records.replaceChildren();
  let data;
  try { data = read(); } catch { records.textContent = "저장 데이터를 읽을 수 없습니다."; return; }
  // Assign stable IDs to records created by earlier versions.
  if (data.some(item => !item.id)) {
    data = data.map(item => ({ ...item, id: item.id || crypto.randomUUID() }));
    if (!save(data)) return;
  }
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
      button.addEventListener("click", () => {
        const latest = read();
        if (!latest.some(record=>record.id===item.id)) { render(); return; }
        if (save(latest.map(record=>record.id===item.id?{...record,reply:reply.value.trim(),status:state.value,processedAt:new Date().toISOString()}:record))) { feedback.textContent="처리 내용이 저장되었습니다."; render(); }
      });
      body.append(replyLabel,stateLabel,button);
    }
    card.append(body); records.append(card);
  });
}
form?.addEventListener("submit", event => {
  event.preventDefault();
  const title=document.querySelector("#title").value.trim(), content=document.querySelector("#content").value.trim();
  if(!title || !content) { feedback.textContent="제목과 내용을 입력하세요."; return; }
  const item={id:crypto.randomUUID(),category:document.querySelector("#category").value,title,content,createdAt:new Date().toISOString()};
  if(save([item,...read()])) { form.reset(); feedback.textContent="공지사항이 게시되었습니다."; render(); }
});
filter?.addEventListener("change", render);
document.querySelector("#refresh")?.addEventListener("click",render);
window.addEventListener("storage",event=>{if(event.key===key)render();});
render();
