import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../auth";

const options = {
  tripType: ["סוג הטיול", "עצמאי", "זוגי", "משפחתי", "קבוצתי"],
  difficulty: ["רמת קושי", "קל", "בינוני", "קשה"],
  transport: ["אמצעי תחבורה", "רכב", "תחבורה ציבורית", "הליכה", "אופניים"],
  pace: ["קצב הטיול", "רגוע", "בינוני", "אינטנסיבי"],
  budget: ["תקציב", "נמוך", "בינוני", "גבוה"],
  accessibility: ["נגישות", "ללא דרישות מיוחדות", "נגישות לכיסאות גלגלים", "מסלולים קלים"]
};
const interests = ["טבע ונופים", "היסטוריה", "תרבות", "אוכל", "אטרקציות", "קניות"];

export default function Profile() {
  const [user, setUser] = useState(null);
  const [preferences, setPreferences] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    Promise.all([api("/me"), api("/preferences")])
      .then(([u, p]) => { setUser(u); setPreferences(p); })
      .catch(err => setError(err.message));
  }, []);

  const update = (field, value) => {
    setPreferences(prev => ({ ...prev, [field]: value }));
    setMessage("");
  };
  const save = async e => {
    e.preventDefault();
    setBusy(true); setError(""); setMessage("");
    try {
      setPreferences(await api("/preferences", { method: "PUT", body: JSON.stringify(preferences) }));
      setMessage(user.demo ? "ההעדפות נשמרו להדגמה הנוכחית" : "ההעדפות נשמרו בהצלחה");
    } catch(err) { setError(err.message); }
    finally { setBusy(false); }
  };

  return <main style={styles.page}>
    <section style={styles.card}>
      <h1>הפרופיל האישי שלי</h1>
      {error && <p role="alert" style={{color:"#b91c1c"}}>{error}</p>}
      {!preferences && !error && <p>טוען העדפות...</p>}
      {user && preferences && <form onSubmit={save}>
        <p><strong>שם:</strong> {user.fullName}</p>
        {user.email && <p><strong>אימייל:</strong> {user.email}</p>}
        <fieldset disabled={busy} style={{border:0,padding:0}}>
          <legend>העדפות הטיול שלי</legend>
          <fieldset style={{margin:"16px 0"}}>
            <legend>תחומי עניין</legend>
            {interests.map(item => <label key={item} style={{display:"block"}}>
              <input type="checkbox" checked={preferences.interests.includes(item)}
                onChange={() => update("interests", preferences.interests.includes(item)
                  ? preferences.interests.filter(i => i !== item) : [...preferences.interests, item])}/>
              {" "}{item}
            </label>)}
          </fieldset>
          {Object.entries(options).map(([field, [label, ...values]]) =>
            <label key={field} style={{display:"block"}}>{label}
              <select style={styles.input} value={preferences[field]} onChange={e => update(field,e.target.value)}>
                {values.map(value => <option key={value}>{value}</option>)}
              </select>
            </label>
          )}
          <button style={styles.button} type="submit">{busy ? "שומר..." : "שמירת שינויים"}</button>
        </fieldset>
      </form>}
      {message && <p role="status" style={{color:"#166534"}}>{message}</p>}
      <p><Link to="/home">חזרה למסך הבית</Link></p>
    </section>
  </main>;
}

const styles = {
  page:{minHeight:"100vh",background:"#f4f7fb",display:"flex",justifyContent:"center",alignItems:"center",direction:"rtl",fontFamily:"Arial",padding:20},
  card:{background:"white",width:400,maxWidth:"100%",padding:30,borderRadius:15,boxShadow:"0 4px 20px #0001"},
  input:{width:"100%",boxSizing:"border-box",padding:12,margin:"10px 0 20px",border:"1px solid #ddd",borderRadius:7},
  button:{width:"100%",padding:13,background:"#2563eb",color:"white",border:0,borderRadius:7,cursor:"pointer"}
};
