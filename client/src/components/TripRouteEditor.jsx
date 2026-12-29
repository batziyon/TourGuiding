import React, {useEffect, useRef, useState} from "react";
import {api, getUser} from "../auth";
import {editStops} from "../routeEditor.mjs";
import "./TripRouteEditor.css";

const MAX_SAVED = 200;
export function SavedTripList({onOpen, refreshKey, disabled, initialOpen=false}) {
  const [open,setOpen]=useState(initialOpen);
  const [trips,setTrips]=useState([]);
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState("");
  const seq=useRef(0);
  const demo=Boolean(getUser()?.demo);
  useEffect(()=>{
    if(!open||demo) return;
    const request=++seq.current;
    setLoading(true);setError("");
    api("/trips/saved").then(data=>{if(seq.current===request)setTrips(data.trips||[]);})
      .catch(e=>{if(seq.current===request)setError(e.message);})
      .finally(()=>{if(seq.current===request)setLoading(false);});
    return ()=>{seq.current++;};
  },[open,refreshKey,demo]);
  if(demo)return null;
  return <section className="route-saved" aria-label="המסלולים שלי">
    <div className="route-toolbar"><h2>המסלולים שלי</h2><button type="button" className="route-btn" onClick={()=>setOpen(v=>!v)} aria-expanded={open}>{open?"הסתר מסלולים שמורים":"הצג מסלולים שמורים"}</button></div>
    {open&&<div>{loading&&<p role="status">טוען מסלולים...</p>}{error&&<p role="alert">{error} <button type="button" className="route-btn" onClick={()=>{setOpen(false);}}>סגור ופתח שוב לניסיון חוזר</button></p>}
      {!loading&&!error&&!trips.length&&<p>אין עדיין מסלולים שמורים בחשבון שלך.</p>}
      <ul className="route-saved-list">{trips.slice(0,MAX_SAVED).map(trip=><li key={trip.trip_id}><span><strong>{trip.destination}</strong> · {trip.stops.length} תחנות · {trip.duration_value} {trip.duration_unit==="days"?"ימים":"שעות"}</span><button type="button" className="route-btn" disabled={disabled} onClick={()=>onOpen(trip)}>פתח מסלול שמור</button></li>)}</ul></div>}
  </section>;
}

// Retain the existing TripPlanner as source of truth for map and reviews; changes are
// drafts until Save. Cancelled dialogs and failed requests never mutate planResult.
export default function TripRouteEditor({plan, selectedOrder, onSelect, onFilterDay, onChange, onSaved, busy, setBusy, dirty}) {
  const [day,setDay]=useState("all");
  const [dialog,setDialog]=useState(null);
  const [candidates,setCandidates]=useState([]);
  const [loading,setLoading]=useState(false);
  const [saving,setSaving]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [timingWarning,setTimingWarning]=useState("");
  const dialogRef=useRef(null);
  const requestId=useRef(0);
  const saveLock=useRef(false);
  const demo=Boolean(getUser()?.demo);
  const totalDays=plan.duration_unit==="hours"?1:plan.duration_value;
  const locked=busy||saving;
  useEffect(()=>()=>{requestId.current++;},[]);
  useEffect(()=>{if(dialog)dialogRef.current?.scrollIntoView({block:"nearest",behavior:"smooth"});},[dialog]);

  const visible=plan.stops.filter(s=>day==="all"||String(s.day)===day);
  const anchor=plan.stops.find(s=>s.order===selectedOrder)||visible[0]||plan.stops[0];
  const changeDay=value=>{
    setDay(value);onFilterDay(value);
    const matching=plan.stops.filter(s=>value==="all"||String(s.day)===value);
    if(matching.length&&!matching.some(s=>s.order===selectedOrder))onSelect(matching[0].order);
  };
  const apply=(action)=>{
    if(locked)return;
    try{
      const old=plan.stops.find(s=>s.order===action.order);
      const result=editStops(plan,action);
      const target=action.type==="replace"||action.type==="add"?action.stop:old;
      const next=result.stops.find(s=>s.name===target?.name)||result.stops.find(s=>s.day===old?.day)||result.stops[0];
      onChange({...plan,stops:result.stops},next?.order);
      if(day!=="all"&&next&&String(next.day)!==day){setDay(String(next.day));onFilterDay(String(next.day));}
      setTimingWarning(result.warning);setNotice("המסלול עודכן בטיוטה. לשמירה בחשבון לחצו על שמירת מסלול.");
      setError("");setDialog(null);requestId.current++;setLoading(false);
    }catch(e){setError(e.message);}
  };
  const openSuggestions=async(stop,mode)=>{
    if(locked||!stop)return;
    const rid=++requestId.current;
    setDialog({mode,order:stop.order,name:stop.name});setCandidates([]);setLoading(true);setError("");setNotice("");
    try{
      const data=await api("/trips/alternatives",{method:"POST",body:JSON.stringify({
        destination:plan.destination,origin:stop,stops:plan.stops,preferences:{...plan.preferences,transport:plan.transport}
      })});
      if(rid!==requestId.current)return;
      setCandidates(data.alternatives||[]);
      if(data.message)setNotice(data.message);
    }catch(e){if(rid===requestId.current)setError(e.message);}
    finally{if(rid===requestId.current)setLoading(false);}
  };
  const cancel=()=>{requestId.current++;setDialog(null);setCandidates([]);setLoading(false);setError("");setNotice("הפעולה בוטלה. המסלול לא השתנה.");};
  const save=async()=>{
    if(saveLock.current||locked||demo)return;
    saveLock.current=true;setSaving(true);setBusy(true);setError("");setNotice("");
    try{
      const data=await api("/trips/save",{method:"POST",body:JSON.stringify({
        trip_id:plan.trip_id??null,revision:plan.revision??0,destination:plan.destination,
        duration_value:plan.duration_value,duration_unit:plan.duration_unit,transport:plan.transport,
        start_time:plan.start_time||"09:00",preferences:{...plan.preferences,transport:plan.transport},
        is_fallback:Boolean(plan.is_fallback),stops:plan.stops
      })});
      onSaved({...plan,...data},selectedOrder);setNotice("המסלול נשמר בהצלחה בחשבון האישי.");setTimingWarning((data.warnings||[]).join(" "));
    }catch(e){setError(e.message+" הטיוטה נשארה פתוחה לניסיון חוזר.");}
    finally{saveLock.current=false;setSaving(false);setBusy(false);}
  };
  return <div className="route-editor">
    <div className="route-toolbar">
      <label>הצגת תחנות לפי יום <select value={day} onChange={e=>changeDay(e.target.value)} disabled={locked||Boolean(dialog)}><option value="all">כל הימים</option>{Array.from({length:totalDays},(_,i)=><option value={i+1} key={i}>יום {i+1}</option>)}</select></label>
      <button className="route-btn" type="button" disabled={locked||!anchor||Boolean(dialog)} onClick={()=>openSuggestions(anchor,"add")}>הוסף תחנה</button>
      <button className="route-btn route-primary" type="button" disabled={locked||demo||Boolean(dialog)} onClick={save}>{saving?"שומר...":"שמור מסלול"}</button>
    </div>
    <div className="route-status" aria-live="polite">{dirty?"יש שינויים שלא נשמרו":plan.is_saved?"המסלול שמור בחשבון":"מסלול פעיל – טרם נשמר בחשבון"}{demo&&" · בחשבון הדגמה לא ניתן לשמור."}</div>
    {timingWarning&&<p role="status" className="route-warning">{timingWarning}</p>}
    {error&&<p role="alert" className="route-error">{error}</p>}
    {notice&&<p role="status" className="route-notice">{notice}</p>}
    {!visible.length&&<p>אין תחנות ביום שנבחר.</p>}
    <div className="route-stops">{visible.map(stop=>{
      const index=plan.stops.findIndex(s=>s.order===stop.order);
      return <article className={"route-stop"+(selectedOrder===stop.order?" active":"")} key={stop.order}>
        <button className="route-stop-title" type="button" onClick={()=>onSelect(stop.order)} aria-pressed={selectedOrder===stop.order}>
          <span className="route-stop-number">{stop.order}</span><strong>{stop.name}</strong><span className="route-time">יום {stop.day} · {stop.estimated_arrival}</span>
        </button>
        <p>{stop.description}</p><small>{stop.location_name} · ביקור {stop.duration_minutes} דק׳{stop.travel_minutes!=null&&stop.travel_minutes>0&&" · מעבר כ-"+stop.travel_minutes+" דק׳"}</small>
        <div className="route-actions">
          <button type="button" className="route-btn" disabled={locked||Boolean(dialog)} onClick={()=>openSuggestions(stop,"replace")}>החלף תחנה</button>
          <button type="button" className="route-btn" aria-label={"העבר למעלה: "+stop.name} disabled={locked||Boolean(dialog)||index===0||plan.stops[index-1].day!==stop.day} onClick={()=>apply({type:"move",order:stop.order,delta:-1})}>↑ למעלה</button>
          <button type="button" className="route-btn" aria-label={"העבר למטה: "+stop.name} disabled={locked||Boolean(dialog)||index===plan.stops.length-1||plan.stops[index+1].day!==stop.day} onClick={()=>apply({type:"move",order:stop.order,delta:1})}>↓ למטה</button>
          {totalDays>1&&<label>העבר ליום <select aria-label={"העבר ליום: "+stop.name} disabled={locked||Boolean(dialog)} value={stop.day} onChange={e=>apply({type:"day",order:stop.order,day:e.target.value})}>{Array.from({length:totalDays},(_,i)=><option value={i+1} key={i}>{i+1}</option>)}</select></label>}
          <button type="button" className="route-btn route-danger" disabled={locked||Boolean(dialog)||plan.stops.length===1} onClick={()=>{setDialog({mode:"delete",order:stop.order,name:stop.name});setError("");setNotice("");}}>מחק תחנה</button>
        </div></article>;
    })}</div>
    {dialog&&<section className="route-dialog" ref={dialogRef} role="region" aria-label={dialog.mode==="delete"?"אישור מחיקה":"בחירת תחנה חלופית"}>
      <h3>{dialog.mode==="delete"?"הסרת תחנה מהמסלול":dialog.mode==="replace"?"חלופות קרובות ל-"+dialog.name:"תחנות חדשות ליד "+dialog.name}</h3>
      {dialog.mode==="delete"?<><p>להסיר את {dialog.name} מהטיוטה? שאר התחנות יישמרו.</p><button type="button" className="route-btn route-danger" onClick={()=>apply({type:"delete",order:dialog.order})}>אישור מחיקה</button></>:<>
        {loading&&<p role="status">מחפש תחנות מתאימות...</p>}
        {candidates.map((c,i)=><div className="route-candidate" key={c.name+i}><strong>{c.name}</strong> · {c.distance_km} ק״מ בקו אווירי<p>{c.description}</p><small>{c.location_name} · {c.duration_minutes} דק׳ · {c.source==="ai"?"הצעת AI – יש לוודא פרטים לפני יציאה":"מאגר מקומי"}</small><button type="button" className="route-btn route-primary" onClick={()=>apply({type:dialog.mode,order:dialog.order,stop:c})}>{dialog.mode==="replace"?"בחר והחלף":"הוסף למסלול"}</button></div>)}
        {!loading&&!candidates.length&&<button type="button" className="route-btn" onClick={()=>openSuggestions(plan.stops.find(s=>s.order===dialog.order),dialog.mode)}>נסה שוב</button>}
      </>}
      <button type="button" className="route-btn" onClick={cancel}>ביטול</button>
    </section>}
    <p className="route-hint">זמני המעבר הם אומדן מרחק ותחבורה בלבד, לא נתוני ניווט בזמן אמת.</p>
  </div>;
}

export function RouteOverview({stops,selectedOrder,onSelect}) {
  if(!stops.length)return null;
  const lats=stops.map(s=>s.lat),lngs=stops.map(s=>s.lng);
  const loLat=Math.min(...lats),hiLat=Math.max(...lats),loLng=Math.min(...lngs),hiLng=Math.max(...lngs);
  const point=s=>[hiLng===loLng?150:24+(s.lng-loLng)/(hiLng-loLng)*252,hiLat===loLat?90:20+(hiLat-s.lat)/(hiLat-loLat)*140];
  return <figure className="route-overview"><figcaption>סקירת תחנות המסלול (סכמה בלבד)</figcaption>
    <svg viewBox="0 0 300 180" role="img" aria-label="כל תחנות המסלול לפי מיקום יחסי">
      <polyline points={stops.map(s=>point(s).join(",")).join(" ")} fill="none" stroke="#94a3b8" strokeWidth="2" strokeDasharray="4 4"/>
      {stops.map(s=>{const [x,y]=point(s);return <g key={s.order} transform={`translate(${x} ${y})`}><circle r="12" fill={s.order===selectedOrder?"#1d4ed8":"#64748b"}/><text textAnchor="middle" dominantBaseline="central" fontSize="10" fill="white">{s.order}</text><title>{s.name}</title></g>;})}
    </svg>
    <div className="route-map-keys">{stops.map(s=><button type="button" key={s.order} className="route-btn" aria-pressed={selectedOrder===s.order} onClick={()=>onSelect(s.order)}>{s.order}. {s.name}</button>)}</div>
  </figure>;
}
