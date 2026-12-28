const page=document.body.dataset.page;
const date=document.querySelector("#date");
const target=document.querySelector("#target");
const details=document.querySelector("#details");
const metrics=document.querySelector("#metrics");
const charts=document.querySelector("#charts");
const initial=new URLSearchParams(location.search).get("target");
const place=()=>Number(target?.value ?? initial ?? (page==="station"?"1":"0"))===1?1:0;
date.value=Transit.date();
let revision=0;
const fmt=n=>n==null?"—":Number(n).toLocaleString("ko-KR",{maximumFractionDigits:2});
function node(tag,value){
  const el=document.createElement(tag);
  el.textContent=value;
  return el;
}
function table(headers,rows){
  const el=document.createElement("table");
  const head=el.createTHead().insertRow();
  for(const name of headers)head.append(node("th",name));
  const body=el.createTBody();
  for(const row of rows){
    const line=body.insertRow();
    for(const value of row)line.insertCell().textContent=value;
  }
  return el;
}
const hourLabel = h => String(h).padStart(2,"0")+":00";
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
    const runs = points.join("|").split(/(?:[|]{2,})/).map(run=>run.split("|").filter(Boolean));
    for(const available of runs) if (available.length) svg += `<polyline points="${available.join(" ")}" fill="none" stroke="${color}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" stroke-dasharray="${dashed ? "6 5" : ""}"/>`;
    values.forEach((v,i)=>{if(v !== null && hours.length<=25) svg+=`<circle cx="${x(i)}" cy="${y(v)}" r="3.5" stroke="${color}" stroke-width="2" fill="white"><title>${hourLabel(hours[i])} · ${fmt(v)}${unit}</title></circle>`;});
  });
  return `<article class="panel"><h2>${title}</h2><p>${description}</p><div class="legend">${series.map(s=>`<span class="${s.dashed ? "forecast-legend" : ""}" style="--color:${s.color}">${s.label}</span>`).join("")}<span style="--color:#8295b1">점선 · 예측</span></div><svg class="chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="${title}">${svg}</svg></article>`;
}

function lookup(rows,key){
  const map=new Map();
  for(const row of rows){
    const id=key(row),previous=map.get(id);
    if(!previous||Date.parse(previous.generated_at)<Date.parse(row.generated_at))map.set(id,row);
  }
  return map;
}
async function render(){
  const token=++revision, day=date.value, site=place();
  details.textContent="데이터를 불러오는 중입니다.";
  metrics.replaceChildren();charts.replaceChildren();
  try{
    await AdminAccess;
    const stationIds=site?["yeouido-5","yeouido-9"]:["gangnam-sinbundang"];
    const lines=Transit.lines.filter(line=>stationIds.includes(line.id));
    const lot=site?"parking-3":"parking-1";
    const [actual,predicted,pa,pp]=await Promise.all([
      page==="parking"?[]:Transit.rows("station_actual",day),
      page==="parking"?[]:Transit.rows("station_latest_prediction",day),
      page==="station"?[]:Transit.rows("parking_actual",day),
      page==="station"?[]:Transit.rows("parking_prediction",day)
    ]);
    if(token!==revision)return;
    const firstHour=page==="dashboard"?Math.max(5,Number(document.querySelector("#range")?.value||0)):5;
    const hours=Array.from({length:24-firstHour},(_,i)=>i+firstHour);
    const tableRows=[];
    const a=lookup(actual,r=>r.station_line_id+":"+Transit.minute(r.target_at));
    const p=lookup(predicted,r=>r.station_line_id+":"+Transit.minute(r.target_at));
    details.replaceChildren();
    if(page!=="parking"){
      details.append(node("h2","노선별 승하차 실측·예측"));
      for(const line of lines){
        const series=[["실측 승차",a,"boarding","#176dab",false],["예측 승차",p,"boarding","#176dab",true],["실측 하차",a,"alighting","#a35e21",false],["예측 하차",p,"alighting","#a35e21",true]].map(([label,map,field,color,dashed])=>({
          label,color,dashed,values:hours.map(hour=>map.get(line.id+":"+hour*60)?.[field] ?? null)
        }));
        charts.insertAdjacentHTML("beforeend",chart(line.name,"시간대별 실측과 게시 예측",hours,series,Math.max(1,...series.flatMap(s=>s.values)),"명"));
        for(const hour of hours){
          const key=line.id+":"+hour*60;
          for(const [name,field] of [["승차","boarding"],["하차","alighting"]]){
            const observed=a.get(key)?.[field], forecast=p.get(key)?.[field];
            tableRows.push([line.name,String(hour).padStart(2,"0")+":00",name,fmt(observed),fmt(forecast),fmt(observed==null||forecast==null?null:observed-forecast)]);
          }
        }
      }
      details.append(table(["역·호선","시간","방향","실측","게시 예측","실측−예측"],tableRows));
      const preview=node("button","모델 API 미리보기");
      preview.type="button";
      const hour=document.createElement("input");
      hour.type="number";hour.min="5";hour.max="23";hour.value="8";hour.setAttribute("aria-label","예측 시각");
      const message=node("p","");message.setAttribute("role","status");
      preview.onclick=async()=>{
        if(!hour.value||!hour.checkValidity())return;
        preview.disabled=true;
        try{
          const values=await Promise.all(lines.filter(line=>!line.external).map(async line=>[line.name,...await Transit.model(line,day,Number(hour.value))]));
          message.textContent=values.map(([name,b,d])=>name+" 승차 "+fmt(b)+"명 · 하차 "+fmt(d)+"명").join(" / ");
        }catch(error){message.textContent=error.message;}
        finally{preview.disabled=false;}
      };
      metrics.append(hour,preview,message);
    }
    if(page!=="station"){
      const key=r=>r.parking_id+":"+Transit.minute(r.target_at);
      const av=lookup(pa,key),pv=lookup(pp,key);
      details.append(node("h2","주차 잔여 대수 실측·예측"));
      const rows=[];
      for(let min=0;min<1440;min+=10){
        const x=av.get(lot+":"+min),y=pv.get(lot+":"+min);
        rows.push([String(Math.floor(min/60)).padStart(2,"0")+":"+String(min%60).padStart(2,"0"),fmt(x?.available),fmt(y?.available),fmt(x&&y?x.available-y.available:null)]);
      }
      details.append(table(["시간","실측 잔여","예측 잔여","실측−예측"],rows));
      const parkingHours=Array.from({length:24},(_,i)=>i);
      const series=[["실측",av,false],["예측",pv,true]].map(([label,map,dashed])=>({
        label,dashed,color:"#177854",values:parkingHours.map(hour=>map.get(lot+":"+hour*60)?.available ?? null)
      }));
      charts.insertAdjacentHTML("beforeend",chart(site?"제3주차장":"제1주차장","정각 기준 잔여 대수",parkingHours,series,Math.max(1,...series.flatMap(s=>s.values)),"대"));
    }
  }catch(error){if(token===revision)details.textContent=error.message;}
}
date.addEventListener("change",()=>{if(!date.value)date.value=Transit.date();render();});
target?.addEventListener("change",render);
document.querySelector("#range")?.addEventListener("change",render);
render();
