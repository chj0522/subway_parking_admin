// KMA seasonal formula: https://data.kma.go.kr/climate/windChill/selectWindChillChart.do
export function feelsLike(ta:number,wind:number,rh:number|null,month:number) {
  if(!Number.isFinite(ta)||ta< -60||ta>60)throw Error("Invalid observed temperature");
  const fallback=(reason:string)=>({
    feels_like:ta,feels_like_method:"temperature_fallback",feels_like_fallback_reason:reason,
  });
  if(month>=5&&month<=9) {
    if(rh===null||rh<=0||rh>100)return fallback("humidity_missing");
    const tw=ta*Math.atan(.151977*Math.sqrt(rh+8.313659))+Math.atan(ta+rh)
      -Math.atan(rh-1.676331)+.00391838*rh**1.5*Math.atan(.023101*rh)-4.686035;
    const value=-.2442+.55399*tw+.45535*ta-.0022*tw*tw+.00278*tw*ta+3;
    return {feels_like:Math.round(value*100)/100,feels_like_method:"kma_summer"};
  }
  if(ta>10||wind<1.3)return fallback("outside_winter_conditions");
  const v=(wind*3.6)**.16;
  return {feels_like:Math.round((13.12+.6215*ta-11.37*v+.3965*v*ta)*100)/100,feels_like_method:"kma_winter"};
}
