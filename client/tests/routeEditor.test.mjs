import test from "node:test";
import assert from "node:assert/strict";
import {editStops, reschedule, transferMinutes, sameStop} from "../src/routeEditor.mjs";
const mk=(order,name,day=1,lat=31.77)=>({order,name,day,lat,lng:35.2+order/100,duration_minutes:30,description:"",location_name:"",estimated_arrival:"09:00"});
const a=mk(1,"א"),b=mk(2,"ב"),c=mk(3,"ג",2),alternative=mk(5,"ד");
const plan={stops:[a,b,c],duration_value:2,duration_unit:"days",start_time:"09:00",transport:"הליכה"};
test("replacement preserves other stops and updates arrival/order",()=>{
 const result=editStops(plan,{type:"replace",order:1,stop:alternative});
 assert.deepEqual(result.stops.map(s=>s.name),["ד","ב","ג"]);
 assert.equal(result.stops[0].estimated_arrival,"09:00");
 assert.notEqual(result.stops[1].estimated_arrival,"09:00");
 assert.equal(result.stops[2].estimated_arrival,"09:00");
 assert.equal(plan.stops[0].name,"א");
});
test("add, move, day change and delete operate without mutating source",()=>{
 let stops=editStops(plan,{type:"add",order:1,stop:alternative}).stops;
 assert.deepEqual(stops.map(s=>s.name),["א","ד","ב","ג"]);
 stops=editStops({...plan,stops},{type:"move",order:2,delta:-1}).stops;
 assert.deepEqual(stops.map(s=>s.name),["ד","א","ב","ג"]);
 stops=editStops({...plan,stops},{type:"day",order:3,day:2}).stops;
 assert.deepEqual(stops.map(s=>s.day),[1,1,2,2]);
 stops=editStops({...plan,stops},{type:"delete",order:1}).stops;
 assert.deepEqual(stops.map(s=>s.order),[1,2,3]);
 assert.equal(plan.stops.length,3);
});
test("last stop, duplicate name/coordinates and invalid day rejected",()=>{
 assert.throws(()=>editStops({...plan,stops:[a]},{type:"delete",order:1}));
 assert.throws(()=>editStops(plan,{type:"add",order:1,stop:{...b,name:"ב "}}));
 assert.throws(()=>editStops(plan,{type:"replace",order:1,stop:{...b,name:"other"}}));
 assert.throws(()=>editStops(plan,{type:"day",order:1,day:3}));
 assert.equal(sameStop(a,{...a,name:"new"}),true);
});
test("day reset, travel estimates and time warnings",()=>{
 const result=reschedule(plan.stops,plan);
 assert.equal(result.stops[2].travel_minutes,0);
 assert.equal(result.stops[2].estimated_arrival,"09:00");
 assert.ok(transferMinutes(a,b,"הליכה")>transferMinutes(a,b,"רכב"));
 assert.ok(reschedule([a,b],{...plan,duration_unit:"hours",duration_value:1}).warning);
 assert.throws(()=>reschedule([{...a,duration_minutes:480}],{...plan,start_time:"23:00"}));
});
