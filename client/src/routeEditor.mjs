// Pure route-editing helpers, shared by the React editor and deterministic tests.
const speeds = {"הליכה": [4.5,0], "אופניים":[15,2], "רכב":[30,5], "תחבורה ציבורית":[18,8]};
export function distanceKm(a,b) {
  const r = x=>x*Math.PI/180;
  const p1=r(a.lat), p2=r(b.lat);
  const h=Math.sin((p2-p1)/2)**2+Math.cos(p1)*Math.cos(p2)*Math.sin(r(b.lng-a.lng)/2)**2;
  return 6371*2*Math.asin(Math.sqrt(Math.min(1,Math.max(0,h))));
}
export function transferMinutes(a,b,transport) {
  const [speed,padding] = speeds[transport] || [5,0];
  return Math.max(1,Math.ceil(distanceKm(a,b)/speed*60*1.25+padding));
}
function key(s){return s.name.trim().toLocaleLowerCase().replace(/\s+/g," ");}
export function sameStop(a,b) {return key(a)===key(b)||distanceKm(a,b)<.05;}
export function reschedule(stops, plan) {
  if(!stops.length) throw new Error("יש להשאיר לפחות תחנה אחת במסלול.");
  if(stops.length>200) throw new Error("ניתן לשמור עד 200 תחנות.");
  const [h,m]=(plan.start_time||"09:00").split(":").map(Number);
  if(!Number.isInteger(h)||!Number.isInteger(m)||h<0||h>23||m<0||m>59) throw new Error("שעת התחלה לא תקינה.");
  const start=h*60+m, seen=new Set();
  let minute=start, prev=null, warning="";
  const sorted=[...stops].sort((a,b)=>a.day-b.day);
  const result=sorted.map((s,i)=>{
    if(!Number.isInteger(s.day)||s.day<1||s.day>(plan.duration_unit==="hours"?1:Number(plan.duration_value))) throw new Error("יום התחנה מחוץ למשך הטיול.");
    if(seen.has(key(s))) throw new Error("לא ניתן להוסיף תחנה כפולה.");
    seen.add(key(s));
    const travel=prev&&prev.day===s.day?transferMinutes(prev,s,plan.transport):0;
    minute=prev&&prev.day===s.day?minute+travel:start;
    if(minute+Number(s.duration_minutes)>1440) throw new Error("המסלול חורג מסוף היום. העבירו או הסירו תחנה.");
    if(plan.duration_unit==="hours"&&minute+Number(s.duration_minutes)>start+Number(plan.duration_value)*60) warning="המסלול המעודכן חורג ממשך הטיול שנבחר.";
    const out={...s,order:i+1,travel_minutes:travel,estimated_arrival:String(Math.floor(minute/60)).padStart(2,"0")+":"+String(minute%60).padStart(2,"0")};
    minute+=Number(s.duration_minutes);
    prev=s;
    return out;
  });
  return {stops:result,warning};
}
export function editStops(plan, action) {
  const stops=plan.stops.map(s=>({...s}));
  const i=stops.findIndex(s=>s.order===action.order);
  if(i<0) throw new Error("התחנה אינה קיימת במסלול.");
  if(action.type==="replace"||action.type==="add"){
    if(!action.stop||stops.some(s=>sameStop(s,action.stop))) throw new Error("התחנה כבר קיימת במסלול או לא תקינה.");
    const {distance_km,source,...candidate}=action.stop;
    const newStop={...candidate,day:stops[i].day};
    if(action.type==="replace") stops.splice(i,1,newStop);
    else stops.splice(i+1,0,newStop);
  }else if(action.type==="delete"){
    stops.splice(i,1);
  }else if(action.type==="move"){
    const j=i+action.delta;
    if(j<0||j>=stops.length||stops[j].day!==stops[i].day) return {stops:plan.stops,warning:""};
    [stops[i],stops[j]]=[stops[j],stops[i]];
  }else if(action.type==="day"){
    stops[i].day=Number(action.day);
    const moved=stops.splice(i,1)[0];
    stops.push(moved);
  }else throw new Error("פעולה לא מוכרת.");
  return reschedule(stops,plan);
}
