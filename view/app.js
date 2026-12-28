// Sample forecasts use the same anchors and capacities as the user interface.
const anchors = [
  [0, [[0,0],[0,0]], [110,165]], [5, [[320,210],[180,140]], [108,160]],
  [8, [[4200,8650],[2900,6100]], [34,52]], [12, [[3610,3840],[2150,2380]], [78,116]],
  [18, [[8840,4610],[7200,3140]], [22,39]], [21, [[3950,2600],[1820,1340]], [102,148]],
  [24, [[0,0],[0,0]], [110,165]]
];
const capacities = [120,180];
const names = ["강남역","여의도역"];
const page = document.body.dataset.page;
const date = document.querySelector("#date");
const target = document.querySelector("#target");
const requestedTarget = new URLSearchParams(location.search).get("target");
const selectedTarget = requestedTarget === "0" || requestedTarget === "1" ? requestedTarget : page === "station" ? "1" : "0";
if (page !== "dashboard") {
  const index = Number(selectedTarget);
  const label = page === "station" ? names[index] : `한강공원 제${index * 2 + 1}주차장`;
  document.querySelector("#selected-target").textContent = label;
  document.querySelector("h1").textContent = label + (page === "station" ? " 승하차 예측" : " 혼잡 예측");
  const active = document.querySelector(`[data-target="${page}-${selectedTarget}"]`);
  active.classList.add("active");
  active.setAttribute("aria-current", "page");
}
const metrics = document.querySelector("#metrics");
const charts = document.querySelector("#charts");
const details = document.querySelector("#details");
const fmt = n => Math.round(n).toLocaleString("ko-KR");
const hourLabel = h => String(h % 24).padStart(2,"0") + ":00";
const iconPaths = {
  grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  car: '<path d="m5 10 2-5h10l2 5M4 10h16l1 3v5H3v-5l1-3ZM5 18v2m14-2v2M7 14h.01M17 14h.01"/>',
  train: '<rect x="5" y="3" width="14" height="16" rx="4"/><path d="M5 11h14M12 3v8M8 15h.01M16 15h.01M9 19l-2 3m8-3 2 3"/>',
  city: '<path d="M2 21h20M4 21V12h4v9m2 0V7h4v14m2 0V3h3v18M17.5 3V1M5 15h2m4-5h2m4-4h1"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>',
  parking: '<rect x="3" y="3" width="18" height="18" rx="4"/><path d="M9 17V7h4a3 3 0 0 1 0 6H9"/>'
};
function icon(name) {
  return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + iconPaths[name] + '</svg>';
}
document.querySelectorAll("[data-icon]").forEach(node => node.innerHTML = icon(node.dataset.icon));
const today = new Intl.DateTimeFormat("en-CA",{timeZone:"Asia/Seoul",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date());
date.value = today;
// Korean holiday dates verified for 2026 and available 2027 calendar data.
const holidayDates = {
  "2026-01-01":"신정","2026-02-16":"설 연휴","2026-02-17":"설날","2026-02-18":"설 연휴",
  "2026-03-01":"삼일절","2026-03-02":"대체공휴일","2026-05-01":"노동절","2026-05-05":"어린이날",
  "2026-05-24":"부처님 오신 날","2026-05-25":"대체공휴일","2026-06-03":"지방선거일","2026-06-06":"현충일",
  "2026-08-15":"광복절","2026-08-17":"대체공휴일","2026-09-24":"추석 연휴","2026-09-25":"추석","2026-09-26":"추석 연휴",
  "2026-10-03":"개천절","2026-10-05":"대체공휴일","2026-10-09":"한글날","2026-12-25":"성탄절",
  "2027-01-01":"신정","2027-02-06":"설 연휴","2027-02-07":"설날","2027-02-08":"설 연휴","2027-02-09":"대체공휴일",
  "2027-03-01":"삼일절","2027-05-01":"노동절","2027-05-03":"대체공휴일","2027-05-05":"어린이날","2027-05-13":"부처님 오신 날",
  "2027-06-06":"현충일","2027-08-15":"광복절","2027-08-16":"대체공휴일","2027-09-14":"추석 연휴","2027-09-15":"추석","2027-09-16":"추석 연휴",
  "2027-10-03":"개천절","2027-10-04":"대체공휴일","2027-10-09":"한글날","2027-10-11":"대체공휴일","2027-12-25":"성탄절","2027-12-27":"대체공휴일"
};
function dateClassification(value) {
  const weekday = new Date(value + "T12:00:00+09:00").getUTCDay();
  const holiday = holidayDates[value];
  const weekend = weekday === 0 || weekday === 6;
  const type = holiday ? "holiday" : weekday === 0 ? "sunday" : weekday === 6 ? "saturday" : "weekday";
  const knownYear = ["2026", "2027"].includes(value.slice(0,4));
  return { weekday, holiday, weekend, type, knownYear };
}
function selectedDay() {
  return dateClassification(date.value).type;
}
function updateDateInfo() {
  const info = dateClassification(date.value);
  const day = ["일","월","화","수","목","금","토"][info.weekday] + "요일";
  const label = info.holiday ? "공휴일 (" + info.holiday + ")" : info.knownYear ? "공휴일 아님" : "공휴일 정보 미등록";
  const output = document.querySelector("#date-info");
  output.textContent = day + " · " + (info.weekend ? "주말" : "평일") + " · " + label;
  output.classList.toggle("holiday", Boolean(info.holiday));
}
function sample(hour) {
  const i = anchors.findIndex(a => a[0] >= hour);
  const a = anchors[Math.max(0,i-1)], b = anchors[i];
  const fraction = a[0] === b[0] ? 0 : (hour-a[0])/(b[0]-a[0]);
  const lerp = (x,y) => Math.round(x+(y-x)*fraction);
  return { stations: a[1].map((pair,j) => pair.map((v,k) => lerp(v,b[1][j][k]))), parking: a[2].map((v,j) => lerp(v,b[2][j])) };
}
function stationAt(hour,index) {
  const factor = {weekday:1,saturday:.72,sunday:.65,holiday:.60}[selectedDay()];
  return sample(hour).stations[index].map(n => Math.round(n*factor));
}
const occupancy = (hour, indices) => {
  const capacity = indices.reduce((sum,i)=>sum+capacities[i],0);
  const free = indices.reduce((sum,i)=>sum+sample(hour).parking[i],0);
  return (capacity-free)/capacity*100;
};
const currentHour = () => Number(new Intl.DateTimeFormat("en-GB",{timeZone:"Asia/Seoul",hour:"2-digit",hourCycle:"h23"}).format(new Date()));
function metric(label,value,description,type,color,percent) {
  return `<article class="metric"><div class="metric-top"><span class="metric-icon ${color}">${icon(type)}</span><div><div class="metric-label">${label}</div><div class="metric-value">${value}</div></div></div><p>${description}</p>${percent === undefined ? "" : `<div class="track"><span style="width:${percent}%"></span></div>`}</article>`;
}
function chart(title,description,hours,series,max,unit) {
  const width=720,height=290,left=62,right=18,top=20,bottom=40;
  const x=i=>left+i*(width-left-right)/Math.max(1,hours.length-1);
  const y=v=>top+(1-v/max)*(height-top-bottom);
  let svg = "";
  for(let i=0;i<=5;i++) {
    const v=max*i/5;
    svg += `<line x1="${left}" x2="${width-right}" y1="${y(v)}" y2="${y(v)}" stroke="#dce4ee"/><text x="${left-8}" y="${y(v)+4}" text-anchor="end" font-size="12" fill="#52647d">${fmt(v)}${unit}</text>`;
  }
  hours.forEach((hour,i)=>{
    if(i%Math.ceil(hours.length/10)===0 || i===hours.length-1) svg += `<text x="${x(i)}" y="${height-12}" text-anchor="middle" font-size="11" fill="#52647d">${String(hour).padStart(2,"0")}시</text>`;
  });
  series.forEach(({values,color,dashed=false})=>{
    const points = values.map((v,i)=>v === null ? null : `${x(i)},${y(v)}`);
    const available = points.filter(Boolean);
    if (available.length) svg += `<polyline points="${available.join(" ")}" fill="none" stroke="${color}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" stroke-dasharray="${dashed ? "6 5" : ""}"/>`;
    values.forEach((v,i)=>{if(v !== null && hours.length<=25) svg+=`<circle cx="${x(i)}" cy="${y(v)}" r="3.5" stroke="${color}" stroke-width="2" fill="white"><title>${hourLabel(hours[i])} · ${fmt(v)}${unit}</title></circle>`;});
  });
  return `<article class="panel"><h2>${title}</h2><p>${description}</p><div class="legend">${series.map(s=>`<span class="${s.dashed ? "forecast-legend" : ""}" style="--color:${s.color}">${s.label}</span>`).join("")}<span style="--color:#8295b1">점선 · 예측</span></div><svg class="chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="${title}">${svg}</svg></article>`;
}
function table(headers, rows) {
  return `<div class="table-wrap"><table><thead><tr>${headers.map(h=>`<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map(cell=>`<td>${cell}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}
const hours=Array.from({length:19},(_,i)=>i+5);
const parkingHours=Array.from({length:25},(_,i)=>i);
// Demonstration observations only. Future time slots have no observed value.
function observationAvailable(hour, interval) {
  if (date.value < today) return true;
  if (date.value > today) return false;
  const parts = new Intl.DateTimeFormat("en-GB",{timeZone:"Asia/Seoul",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).formatToParts(new Date());
  const now = Number(parts.find(p=>p.type==="hour").value) + Number(parts.find(p=>p.type==="minute").value)/60;
  return hour + interval <= now + 1e-8;
}
function sampleDeviation(hour,index,direction) {
  return Math.sin(hour*1.7+index*2.1+direction*1.3+Number(date.value.slice(-2)))*.09;
}
function actualStation(hour,index,direction) {
  if (!observationAvailable(hour,1)) return null;
  return Math.round(stationAt(hour,index)[direction]*(1+sampleDeviation(hour,index,direction)));
}
function actualParking(hour,index) {
  if (!observationAvailable(hour,1/6)) return null;
  return Math.min(capacities[index],Math.max(0,Math.round(sample(hour).parking[index]+capacities[index]*sampleDeviation(hour,index,0)/2)));
}
function actualOccupancy(hour,indices) {
  const values=indices.map(i=>actualParking(hour,i));
  if(values.some(v=>v===null)) return null;
  const capacity=indices.reduce((sum,i)=>sum+capacities[i],0);
  return (capacity-values.reduce((sum,v)=>sum+v,0))/capacity*100;
}
function stationChart(index,start=5) {
  const times=hours.filter(h=>h>=start);
  return chart(`지하철 이용객 추이 · ${names[index]}`,"예측값과 모의 실측값 비교 · 완료된 시간대만 실측 표시",times,[
    {label:"승차 예측",color:"#2655e6",dashed:true,values:times.map(h=>stationAt(h,index)[0])},
    {label:"승차 모의 실측",color:"#2655e6",values:times.map(h=>actualStation(h,index,0))},
    {label:"하차 예측",color:"#ed9b22",dashed:true,values:times.map(h=>stationAt(h,index)[1])},
    {label:"하차 모의 실측",color:"#ed9b22",values:times.map(h=>actualStation(h,index,1))}
  ],10000,"명");
}
function parkingChart(indices,start=0) {
  const times=parkingHours.filter(h=>h>=start && h<24);
  return chart("주차장 점유율 현황 및 예측","예측 점유율과 모의 실측 점유율 비교",times,[
    {label:"예측 점유율",color:"#08a373",dashed:true,values:times.map(h=>occupancy(h,indices))},
    {label:"모의 실측 점유율",color:"#315bce",values:times.map(h=>actualOccupancy(h,indices))}
  ],100,"%");
}
const signed = (value,unit,decimals=0) => value===null ? "—" : (value>0?"+":"")+(decimals?value.toFixed(decimals):fmt(value))+unit;
const observed = (value,unit,decimals=0) => value===null ? "—" : (decimals?value.toFixed(decimals):fmt(value))+unit;
function comparisonSummary(label,pairs,unit,decimals=0) {
  const valid=pairs.filter(([,actual])=>actual!==null);
  if(!valid.length) return `<div class="comparison-item"><strong>${label}</strong><p>실측 데이터 대기</p></div>`;
  const mae=valid.reduce((sum,[forecast,actual])=>sum+Math.abs(actual-forecast),0)/valid.length;
  const avg=valid.reduce((sum,[forecast,actual])=>sum+actual-forecast,0)/valid.length;
  return `<div class="comparison-item"><strong>${label}</strong><span>평균 절대 오차</span><b>${observed(mae,unit,decimals)}</b><p>평균 차이 ${signed(avg,unit,decimals)} · ${valid.length}개 구간</p></div>`;
}
function comparisonPanel(index,indices,range=0) {
  const parkingTimes=Array.from({length:144},(_,i)=>i/6).filter(h=>h>=range);
  const stationTimes=hours.filter(h=>h>=range);
  const items=[];
  if(page!=="station") items.push(comparisonSummary("주차장 점유율",parkingTimes.map(h=>[occupancy(h,indices),actualOccupancy(h,indices)]),"%p",1));
  if(page!=="parking") for(let d=0;d<2;d++) items.push(comparisonSummary(d===0?"승차 인원":"하차 인원",stationTimes.map(h=>[stationAt(h,index)[d],actualStation(h,index,d)]),"명"));
  return `<section class="comparison-section"><h2>예측 오차 분석</h2><p>차이 = 모의 실측 − 예측 · 실제 데이터 연동 전 예시 수치</p><div class="comparison-grid">${items.join("")}</div></section>`;
}
function peakRange(indices) {
  const slots=Array.from({length:144},(_,i)=>i/6).filter(h=>occupancy(h,indices)>=80);
  if(!slots.length) return "혼잡 구간 없음";
  const label=h=>String(Math.floor(h)).padStart(2,"0")+":"+String(Math.round((h%1)*60)).padStart(2,"0");
  return label(slots[0])+" ~ "+label(slots.at(-1));
}

let metricAnimationFrame = 0;
const visibleMetrics = new Map();
function animateMetrics() {
  cancelAnimationFrame(metricAnimationFrame);
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const entries = Array.from(metrics.querySelectorAll(".metric")).flatMap(card => {
    const label = card.querySelector(".metric-label").textContent;
    const node = card.querySelector(".metric-value");
    const match = node.textContent.match(/^([\d,.]+)(%|명|대)$/);
    if (!match) return [];
    const targetValue = Number(match[1].replaceAll(",", ""));
    const start = visibleMetrics.get(label) ?? 0;
    return [{ label, node, targetValue, start, unit: match[2], fill: card.querySelector(".track span") }];
  });
  function draw(progress) {
    const eased = 1 - Math.pow(1 - progress, 2);
    for (const entry of entries) {
      const value = entry.start + (entry.targetValue - entry.start) * eased;
      visibleMetrics.set(entry.label, value);
      entry.node.textContent = (entry.unit === "%" ? value.toFixed(1) : fmt(value)) + entry.unit;
      if (entry.fill) entry.fill.style.width = value + "%";
    }
  }
  if (reducedMotion) { draw(1); return; }
  draw(0);
  const startTime = performance.now();
  function tick(now) {
    const progress = Math.min(1, (now - startTime) / 1600);
    draw(progress);
    if (progress < 1) metricAnimationFrame = requestAnimationFrame(tick);
  }
  metricAnimationFrame = requestAnimationFrame(tick);
}

function render() {
  updateDateInfo();
  const hour=currentHour();
  const index = Number(target?.value ?? selectedTarget);
  const indices = [index];
  const current=sample(hour);
  if(page==="dashboard") {
    const range=Number(document.querySelector("#range").value);
    const [boarding,alighting]=stationAt(hour,index);
    metrics.innerHTML=capacities.map((cap,i)=>metric(`제${i*2+1}주차장 점유율`,occupancy(hour,[i]).toFixed(1)+"%",`사용 ${cap-current.parking[i]}대 / 전체 ${cap}대`,"parking","green",occupancy(hour,[i]))).join("")+
      metric(names[index]+" 승차",fmt(boarding)+"명","현재 시간대 예시","train","",undefined)+metric(names[index]+" 하차",fmt(alighting)+"명","현재 시간대 예시","train","orange",undefined);
    charts.innerHTML=parkingChart([0,1],range)+stationChart(index,range);
    details.innerHTML="<h2>운영 알림</h2>"+table(["기준 시각","위치","상태","내용"],capacities.map((cap,i)=>[date.value+" "+hourLabel(hour),`제${i*2+1}주차장`,`<span class="badge ${occupancy(hour,[i])>=80?"warn":""}">${occupancy(hour,[i])>=80?"혼잡":"정상"}</span>`,`예측 주차 가능 ${current.parking[i]}대`]));
  } else if(page==="parking") {
    const free=indices.reduce((sum,i)=>sum+current.parking[i],0);
    const cap=indices.reduce((sum,i)=>sum+capacities[i],0);
    metrics.innerHTML=metric("현재 기준 점유율",occupancy(hour,indices).toFixed(1)+"%",`총 ${cap}대 중 ${cap-free}대 사용`,"car","green",occupancy(hour,indices))+metric("잔여 면수",fmt(free)+"대","현재 시간대 예시","parking","green")+metric("혼잡 예상 시간",peakRange(indices),"점유율 80% 이상 기준","clock","green");
    charts.innerHTML=parkingChart(indices);
    details.innerHTML="<h2>주차장별 예측 현황</h2>"+table(["주차장명","전체 면수","예상 잔여 면수","예상 점유율","혼잡 예상 시간"],indices.map(i=>[`한강공원 제${i*2+1}주차장`,capacities[i]+"대",current.parking[i]+"대",occupancy(hour,[i]).toFixed(1)+"%",peakRange([i])]));
    details.innerHTML+="<h2 style='margin-top:24px'>10분 단위 주차 가능 대수 비교</h2>"+table(["시간","예측 가능 대수","모의 실측 가능 대수","차이 (실측−예측)","점유율 차이"],Array.from({length:144},(_,i)=>{
      const h=i/6, forecast=sample(h).parking[index], actual=actualParking(h,index);
      const actualRate=actualOccupancy(h,indices);
      return [String(Math.floor(i/6)).padStart(2,"0")+":"+String(i%6*10).padStart(2,"0"),forecast+"대",observed(actual,"대"),signed(actual===null?null:actual-forecast,"대"),signed(actualRate===null?null:actualRate-occupancy(h,indices),"%p",1)];
    }));

  } else {
    const rows=hours.map(h=>[h,...stationAt(h,index)]);
    const totals=rows.reduce(([a,b],[h,u,d])=>[a+u,b+d],[0,0]);
    const peak=rows.reduce((a,b)=>a[1]+a[2]>b[1]+b[2]?a:b);
    metrics.innerHTML=metric("예상 승차",fmt(totals[0])+"명","05:00 ~ 24:00 합계","train","")+metric("예상 하차",fmt(totals[1])+"명","05:00 ~ 24:00 합계","train","orange")+metric("집중 시간대",hourLabel(peak[0])+" ~ "+hourLabel(peak[0]+1),"승하차 합계 최대","clock","green");
    charts.innerHTML=stationChart(index);
    const makeRows=list=>list.map(([h,u,d])=>{
      const au=actualStation(h,index,0), ad=actualStation(h,index,1);
      return [hourLabel(h),fmt(u),observed(au,"명"),signed(au===null?null:au-u,"명"),fmt(d),observed(ad,"명"),signed(ad===null?null:ad-d,"명")];
    });
    details.innerHTML='<h2>시간대별 승하차 예측·실측 비교</h2>'+table(["시간대","승차 예측(명)","승차 모의 실측","승차 차이","하차 예측(명)","하차 모의 실측","하차 차이"],makeRows(rows));

  }
  details.insertAdjacentHTML("afterbegin",comparisonPanel(index,page==="dashboard"?[0,1]:indices,page==="dashboard"?Number(document.querySelector("#range").value):0));
  animateMetrics();
}
date.addEventListener("change",()=>{if(!date.value) date.value=today;render();});
target?.addEventListener("change",render);
document.querySelector("#range")?.addEventListener("change",render);
render();
