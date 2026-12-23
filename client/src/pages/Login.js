import React, { useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, saveSession } from "../auth";


export default function Login() {
  const navigate = useNavigate();


  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);


  const [demoEnabled, setDemoEnabled] = useState(false);
  useEffect(() => {
    api("/demo/status", { authenticated: false }).then(data => setDemoEnabled(data.enabled)).catch(() => {});
  }, []);

  const handleDemo = async () => {
    setLoading(true);
    setError("");
    try {
      saveSession(await api("/demo/login", { method: "POST", authenticated: false }));
      navigate("/home", { replace: true });
    } catch (err) { setError(err.message); }
    finally { setLoading(false); }
  };

  const handleLogin = async (e) => {
    e.preventDefault();
    setError("");


    const normalizedEmail = email.trim().toLowerCase();


    if (!normalizedEmail || !password) {
      setError("יש למלא את כל השדות");
      return;
    }


    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalizedEmail)) {
      setError("כתובת אימייל אינה תקינה");
      return;
    }


    if (password.length < 8) {
      setError("הסיסמה חייבת להכיל לפחות 8 תווים");
      return;
    }


    setLoading(true);


    try {
      const data = await api("/login", {
        method: "POST", authenticated: false,
        body: JSON.stringify({ email: normalizedEmail, password })
      });
      saveSession(data);
      navigate("/home", { replace: true });


    } catch (err) {
      setError(err.message === "Failed to fetch" ? "לא ניתן להתחבר לשרת. נסו שוב." : err.message);
    } finally {
      setLoading(false);
    }
  };


  return (
    <div style={styles.page}>
      <form
        style={styles.card}
        onSubmit={handleLogin}
        noValidate
      >
        <h1>ברוכים הבאים</h1>
        <p>התחברות למערכת TourGuiding</p>


        <label htmlFor="email">כתובת אימייל</label>
        <input
          id="email"
          style={styles.input}
          type="email"
          placeholder="כתובת אימייל"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />


        <label htmlFor="password">סיסמה</label>
        <input
          id="password"
          style={styles.input}
          type="password"
          placeholder="סיסמה"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />


        {error && (
          <p style={styles.error} role="alert">
            {error}
          </p>
        )}


        <button
          style={styles.button}
          type="submit"
          disabled={loading}
        >
          {loading ? "מתחבר..." : "התחברות"}
        </button>


        {demoEnabled && <button type="button" style={{...styles.button, marginTop: 10}} onClick={handleDemo} disabled={loading}>כניסת הדגמה</button>}
        <p>
          עדיין אין חשבון?
          <Link to="/register"> הרשמה</Link>
        </p>
      </form>
    </div>
  );
}


const styles = {
  page: {
    minHeight: "100vh",
    display: "flex",
    justifyContent: "center",
    alignItems: "center",
    background: "#f4f7fb",
    direction: "rtl",
    fontFamily: "Arial"
  },
  card: {
    width: "350px",
    padding: "35px",
    background: "white",
    borderRadius: "15px",
    boxShadow: "0 4px 20px #0001",
    textAlign: "center"
  },
  input: {
    width: "100%",
    boxSizing: "border-box",
    padding: "13px",
    margin: "10px 0",
    border: "1px solid #ddd",
    borderRadius: "7px"
  },
  button: {
    width: "100%",
    padding: "13px",
    background: "#2563eb",
    color: "white",
    border: "none",
    borderRadius: "7px",
    cursor: "pointer"
  },
  error: {
    color: "#dc2626",
    fontSize: "14px"
  }
};