// 작업자 : 최현준
// 작업일 : 2026-12-30
import {serve,upstream} from "../_shared/http.ts";
import {parkingCA} from "./ca.ts";
const client=Deno.createHttpClient({caCerts:[parkingCA]});
serve(async()=>{
  const response=await fetch("https://www.ihangangpark.kr/parking/region/region8",{client,signal:AbortSignal.timeout(10000)});
  if(!response.ok)throw Error("Parking unavailable");
  const html=await response.text();
  const result: Record<string,{capacity:number,occupied:number}>={};
  for(const row of html.matchAll(/<tr\b[^>]*>([\s\S]*?)<\/tr>/gi)){
    const cells=[...row[1].matchAll(/<td\b[^>]*>([\s\S]*?)<\/td>/gi)]
      .map(cell=>cell[1].replace(/<[^>]*>|[\s,]/g,""));
    const lot=cells[0]?.match(/^여의도([123])주차장$/);
    if(!lot||!/^\d+$/.test(cells[3]||"")||!/^\d+$/.test(cells[4]||""))continue;
    const available=Number(cells[3]),capacity=Number(cells[4]);
    if(capacity>0&&available<=capacity)result[lot[1]]={capacity,occupied:capacity-available};
  }
  if(!Object.keys(result).length)throw Error("Parking data unavailable");
  const collectedAt=new Date();
  const targetAt=new Date(Math.floor(collectedAt.getTime()/600000)*600000);
  const rows=Object.entries(result).filter(([id])=>id==="1"||id==="3").map(([id,lot])=>({
    parking_id:`parking-${id}`,target_at:targetAt.toISOString(),capacity:lot.capacity,
    available:lot.capacity-lot.occupied,collected_at:collectedAt.toISOString()
  }));
  const key=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  const url=Deno.env.get("SUPABASE_URL");
  if(rows.length&&key&&url){
    try{
      const saved=await fetch(`${url}/rest/v1/parking_actual?on_conflict=parking_id,target_at`,{
        method:"POST",headers:{apikey:key,Authorization:`Bearer ${key}`,"Content-Type":"application/json",Prefer:"resolution=merge-duplicates,return=minimal"},
        body:JSON.stringify(rows),signal:AbortSignal.timeout(6000)
      });
      if(!saved.ok)console.error("Parking observation save failed",saved.status);
    }catch(error){console.error("Parking observation save failed",String(error));}
  }
  return result;
},60000);
