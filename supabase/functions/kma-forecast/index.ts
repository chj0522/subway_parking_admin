import {feelsLike} from "../kma-weather/feels-like.ts";
const headers={"Access-Control-Allow-Origin":"*","Access-Control-Allow-Headers":"authorization,apikey,content-type","Access-Control-Allow-Methods":"GET,OPTIONS","Cache-Control":"no-store"};
const cache=new Map<string,{data:any,until:number}>();
const kst=(date:Date)=>new Date(date.getTime()+9*3600000).toISOString().replace(/[-:T]/g,"").slice(0,12);
async function api(service:string,params:Record<string,string>,key:string){
  const query=new URLSearchParams({...params,authKey:key,dataType:"JSON",pageNo:params.pageNo||"1",numOfRows:"1000"});
  const r=await fetch("https://apihub.kma.go.kr/api/typ02/openApi/"+service+"?"+query,{signal:AbortSignal.timeout(10000)});
  if(!r.ok)throw Error();
  const json=await r.json();
  if(json.response?.header?.resultCode!=="00")throw Error();
  return json.response.body;
}
async function short(key:string){
  // Eight scheduled cycles daily. Allow an hour for dissemination.
  const cutoff=new Date(Date.now()-3600000),local=new Date(cutoff.getTime()+9*3600000);
  let hour=[23,20,17,14,11,8,5,2].find(h=>h<=local.getUTCHours());
  if(hour===undefined){local.setUTCDate(local.getUTCDate()-1);hour=23;}
  local.setUTCHours(hour,0,0,0);
  const issue=local.toISOString().replace(/[-:T]/g,"").slice(0,12);
  const memo=cache.get("short:"+issue);
  if(memo&&memo.until>Date.now())return memo.data;
  const params={base_date:issue.slice(0,8),base_time:issue.slice(8),nx:"59",ny:"126"};
  const first=await api("VilageFcstInfoService_2.0/getVilageFcst",params,key);
  const rows=[...(first.items?.item||[])];
  for(let page=2;page<=Math.min(5,Math.ceil(first.totalCount/1000));page++){
    const body=await api("VilageFcstInfoService_2.0/getVilageFcst",{...params,pageNo:String(page)},key);
    rows.push(...(body.items?.item||[]));
  }
  const data={rows,issue,available_at:new Date().toISOString()};
  cache.set("short:"+issue,{data,until:Date.now()+1800000});return data;
}
Deno.serve(async req=>{
  if(req.method==="OPTIONS")return new Response(null,{headers});
  if(req.method!=="GET")return Response.json({detail:"GET required"},{status:405,headers});
  const target=new URL(req.url).searchParams.get("target")||"";
  if(!/^\d{10}00$/.test(target))return Response.json({detail:"target=YYYYMMDDHH00 KST"},{status:400,headers});
  const date=new Date(target.slice(0,4)+"-"+target.slice(4,6)+"-"+target.slice(6,8)+"T"+target.slice(8,10)+":00:00+09:00");
  if(!Number.isFinite(date.getTime())||kst(date)!==target||date.getTime()<Date.now()||date.getTime()-Date.now()>10*86400000)
    return Response.json({detail:"미래 10일 이내 정각을 요청하세요."},{status:400,headers});
  const key=Deno.env.get("KMA_API_KEY")||"";
  if(!key)return Response.json({detail:"KMA_API_KEY 설정 필요"},{status:503,headers});
  try{
    // A failed short-range API must not be disguised as out-of-range data.
    const forecast=await short(key);
    const selected=forecast.rows.filter((r:any)=>r.fcstDate+r.fcstTime===target);
    const values=Object.fromEntries(selected.map((r:any)=>[r.category,Number(r.fcstValue)]));
    if(Number.isFinite(values.TMP)){
      const temperature=values.TMP,wind=values.WSD,rh=values.REH;
      let sensation;
      if(!Number.isFinite(wind)||wind<0)
        sensation={feels_like:temperature,feels_like_method:"temperature_fallback",feels_like_fallback_reason:"wind_missing"};
      else sensation=feelsLike(temperature,wind,Number.isFinite(rh)&&rh>0?rh:null,Number(target.slice(4,6)));
      return Response.json({valid_time:date.toISOString(),available_at:forecast.available_at,forecast_issued_at:forecast.issue,
        temperature,...sensation,source:"kma_short",temperature_method:"hourly_forecast"}, {headers});
    }
    // Mid-range temperature has daily minima/maxima, without hourly RH or wind.
    const local=new Date(Date.now()-3600000+9*3600000);
    if(local.getUTCHours()<18)local.setUTCDate(local.getUTCDate()-1);
    local.setUTCHours(18,0,0,0);
    const issue=local.toISOString().replace(/[-:T]/g,"").slice(0,12);
    let mid=cache.get("mid:"+issue)?.data;
    if(!mid){
      const body=await api("MidFcstInfoService/getMidTa",{regId:"11B10101",tmFc:issue},key);
      mid={row:body.items?.item?.[0],available_at:new Date().toISOString()};
      if(!mid.row)throw Error();
      cache.set("mid:"+issue,{data:mid,until:Date.now()+3600000});
    }
    const day=Math.round((Date.parse(target.slice(0,4)+"-"+target.slice(4,6)+"-"+target.slice(6,8))-
      Date.parse(issue.slice(0,4)+"-"+issue.slice(4,6)+"-"+issue.slice(6,8)))/86400000);
    const lo=mid.row["taMin"+day],hi=mid.row["taMax"+day];
    if(lo===undefined||hi===undefined||!Number.isFinite(Number(lo))||!Number.isFinite(Number(hi))||Number(lo)>Number(hi))
      return Response.json({detail:"해당 날짜의 기상청 예보가 제공되지 않습니다."},{status:422,headers});
    const temperature=(Number(lo)+Number(hi))/2;
    return Response.json({valid_time:date.toISOString(),available_at:mid.available_at,forecast_issued_at:issue,
      temperature,feels_like:temperature,feels_like_method:"temperature_fallback",feels_like_fallback_reason:"midrange_no_hourly_humidity_wind",
      source:"kma_mid",temperature_method:"daily_min_max_midpoint",temperature_min:Number(lo),temperature_max:Number(hi)}, {headers});
  }catch{
    return Response.json({detail:"기상청 예보 조회 실패. 단기·중기 API 사용 권한과 제공 상태를 확인하세요."},{status:502,headers});
  }
});
