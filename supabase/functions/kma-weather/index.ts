import {feelsLike} from "./feels-like.ts";
const headers={"Access-Control-Allow-Origin":"*","Access-Control-Allow-Headers":"authorization,apikey,content-type","Access-Control-Allow-Methods":"GET,OPTIONS","Cache-Control":"no-store"};
const cache=new Map<string,{data:unknown,expires:number}>();
Deno.serve(async req=>{
  if(req.method==="OPTIONS")return new Response(null,{headers});
  if(req.method!=="GET")return Response.json({detail:"GET required"},{status:405,headers});
  const stamp=new URL(req.url).searchParams.get("tm")||"";
  if(!/^\d{10}00$/.test(stamp))return Response.json({detail:"tm must be YYYYMMDDHH00 (KST)"},{status:400,headers});
  const date=new Date(stamp.slice(0,4)+"-"+stamp.slice(4,6)+"-"+stamp.slice(6,8)+"T"+stamp.slice(8,10)+":00:00+09:00");
  if(!Number.isFinite(date.getTime())||Date.now()-date.getTime()<0||Date.now()-date.getTime()>48*3600000)
    return Response.json({detail:"Only observations within the past 48 hours are supported"},{status:400,headers});
  const key=Deno.env.get("KMA_API_KEY")?.trim();
  if(!key)return Response.json({detail:"KMA_API_KEY 설정이 필요합니다."},{status:503,headers});
  const saved=cache.get(stamp);
  if(saved&&saved.expires>Date.now())return Response.json(saved.data,{headers});
  try{
    const params=new URLSearchParams({tm:stamp,stn:"108",help:"1",authKey:key});
    const response=await fetch("https://apihub.kma.go.kr/api/typ01/url/kma_sfctm2.php?"+params,{signal:AbortSignal.timeout(8000)});
    if(!response.ok)throw Error();
    const text=await response.text();
    let columns:string[]=[];
    for(const line of text.split(/\r?\n/)){
      const words=line.replace(/^#\s*/,"").trim().split(/\s+/);
      if(words.includes("YYMMDDHHMI")&&words.includes("STN")){columns=words;continue;}
      if(line.startsWith("#")||!columns.length)continue;
      const row=Object.fromEntries(columns.map((c,i)=>[c,words[i]]));
      if(row.YYMMDDHHMI!==stamp||row.STN!=="108")continue;
      const temperature=Number(row.TA),wind_speed=Number(row.WS);
      if(!Number.isFinite(temperature)||!Number.isFinite(wind_speed)||temperature< -60||temperature>60||wind_speed<0||wind_speed>100)throw Error();
      const hm=Number(row.HM);
      const humidity=Number.isFinite(hm)&&hm>0&&hm<=100?hm:null;
      const sensation=feelsLike(temperature,wind_speed,humidity,Number(stamp.slice(4,6)));
      const data={humidity,...sensation,observation_time:date.toISOString(),available_at:new Date().toISOString(),temperature,wind_speed,station:"108",source:"KMA"};
      cache.set(stamp,{data,expires:Date.now()+3600000});
      if(cache.size>48)cache.delete(cache.keys().next().value!);
      return Response.json(data,{headers});
    }
    throw Error();
  }catch{
    return Response.json({detail:"기상청 관측 조회 실패: 인증키 권한과 관측 제공 시각을 확인하세요."},{status:502,headers});
  }
});
