import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";


export default function Login() {
  const navigate = useNavigate();


  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);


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
      const response = await fetch(
        "http://localhost:8000/api/login",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json"
          },
          body: JSON.stringify({
            email: normalizedEmail,
            password
          })
        }
      );


      const data = await response.json();


      if (!response.ok) {
        setError(
          typeof data.detail === "string"
            ? data.detail
            : "ההתחברות נכשלה"
        );
        return;
      }


      sessionStorage.removeItem("preferences");


      sessionStorage.setItem(
        "user",
        JSON.stringify({
          ...data,
          email: normalizedEmail
        })
      );


      navigate("/home", { replace: true });


    } catch (err) {
      setError("לא ניתן להתחבר לשרת. נסו שוב.");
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