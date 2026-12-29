import React, { useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, saveSession } from "../auth";
import "./account.css";

export default function Login() {
  const navigate = useNavigate();
  const [email, setEmail] = useState(() => localStorage.getItem("tourguidingRememberedEmail") || "");
  const [remember, setRemember] = useState(() => Boolean(localStorage.getItem("tourguidingRememberedEmail")));
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(false);
  const [demoEnabled, setDemoEnabled] = useState(false);
  useEffect(() => {
    api("/demo/status", { authenticated: false }).then(data => setDemoEnabled(data.enabled)).catch(() => {});
  }, []);

  const handleDemo = async (profile) => {
    setLoading(true);
    setError("");
    try {
      saveSession(
        await api("/demo/login?profile=" + profile, {
          method: "POST",
          authenticated: false
        })
      );
      navigate("/home", { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleLogin = async e => {
    e.preventDefault(); setError(""); setNotice("");
    const normalizedEmail = email.trim().toLowerCase();
    if (!normalizedEmail || !password) { setError("יש למלא את כל השדות"); return; }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalizedEmail)) { setError("כתובת אימייל אינה תקינה"); return; }
    setLoading(true);
    try {
      saveSession(await api("/login", { method:"POST", authenticated:false, body:JSON.stringify({email:normalizedEmail,password}) }));
      if (remember) localStorage.setItem("tourguidingRememberedEmail", normalizedEmail);
      else localStorage.removeItem("tourguidingRememberedEmail");
      navigate("/home", {replace:true});
    } catch(err) {setError(err.message === "Failed to fetch" ? "לא ניתן להתחבר לשרת. נסו שוב." : err.message);}
    finally {setLoading(false);}
  };
  return <main className="tg-account tg-login" dir="rtl">
    <header className="tg-brand"><span className="tg-brand-icon" aria-hidden="true">⌖</span> TourGuiding</header>
    <h1>ברוכים הבאים</h1>
    <p className="tg-muted">מתכנן טיולים חכם ומדריך AI אישי ליעדים בכל רחבי העולם</p>
    <form className="tg-card tg-login-card" onSubmit={handleLogin} noValidate>
      <label htmlFor="email">כתובת אימייל</label>
      <input id="email" className="tg-input" dir="ltr" type="email" autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)} required />
      <label htmlFor="password">סיסמה</label>
      <input id="password" className="tg-input" dir="ltr" type="password" autoComplete="current-password" value={password} onChange={e=>setPassword(e.target.value)} required />
      <div className="tg-split tg-login-options">
        <label><input type="checkbox" checked={remember} onChange={e=>{setRemember(e.target.checked); if (!e.target.checked) localStorage.removeItem("tourguidingRememberedEmail");}} /> זכור אימייל במכשיר זה</label>
        <button type="button" className="tg-link" onClick={()=>setNotice("איפוס סיסמה עדיין אינו זמין. יש לפנות לצוות הפרויקט.")}>שכחת סיסמה?</button>
      </div>
      {notice && <p role="status" className="tg-info">{notice}</p>}
      {error && <p role="alert" className="tg-error">{error}</p>}
      <button type="submit" className="tg-primary tg-full" disabled={loading}>{loading?"מתחבר...":"התחבר לחשבון ←"}</button>
      {demoEnabled && <section className="tg-demo"><p className="tg-muted">כניסה מהירה לחשבונות הדגמה:</p><div className="tg-grid2">
        <button type="button" className="tg-choice" disabled={loading} onClick={()=>handleDemo("solo")}>מטייל עצמאי</button>
        <button type="button" className="tg-choice" disabled={loading} onClick={()=>handleDemo("family")}>משפחה עם ילדים</button>
      </div></section>}
      <p className="tg-centered">עדיין אין לך חשבון? <Link to="/register">הרשם עכשיו</Link></p>
    </form>
  </main>;
}
