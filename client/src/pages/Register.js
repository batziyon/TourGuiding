import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, saveSession } from "../auth";

export default function Register() {
  const navigate = useNavigate();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleRegister = async (e) => {
    e.preventDefault();
    setError("");

    const cleanName = fullName.trim();
    const cleanEmail = email.trim().toLowerCase();

    if (!cleanName) {
      setError("יש להזין שם מלא");
      return;
    }

    const nameWords = cleanName.split(/\s+/);
    if (nameWords.length < 2) {
      setError("השם המלא חייב להכיל לפחות שתי מילים (שם פרטי ושם משפחה)");
      return;
    }

    if (!cleanEmail || !password) {
      setError("יש למלא את כל השדות");
      return;
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleanEmail)) {
      setError("כתובת אימייל לא תקינה");
      return;
    }

    if (password.length < 8) {
      setError("הסיסמה חייבת להכיל לפחות 8 תווים");
      return;
    }

    setLoading(true);
    try {
      await api("/register", {
        method: "POST",
        authenticated: false,
        body: JSON.stringify({
          full_name: cleanName,
          email: cleanEmail,
          password
        })
      });
      saveSession(
        await api("/login", {
          method: "POST",
          authenticated: false,
          body: JSON.stringify({ email: cleanEmail, password })
        })
      );
      navigate("/preferences");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={styles.page}>
      <form style={styles.card} onSubmit={handleRegister}>
        <h1>יצירת חשבון</h1>
        <p>הצטרפו ל-TourGuiding</p>

        <input
          style={styles.input}
          placeholder="שם מלא (שם פרטי ושם משפחה)"
          value={fullName}
          disabled={loading}
          onChange={(e) => {
            setError("");
            setFullName(e.target.value);
          }}
        />

        <input
          style={styles.input}
          type="email"
          placeholder="כתובת אימייל"
          value={email}
          disabled={loading}
          onChange={(e) => {
            setError("");
            setEmail(e.target.value);
          }}
        />

        <input
          style={styles.input}
          type="password"
          placeholder="סיסמה (לפחות 8 תווים)"
          value={password}
          disabled={loading}
          onChange={(e) => {
            setError("");
            setPassword(e.target.value);
          }}
        />

        {error && <p style={{ color: "red" }}>{error}</p>}

        <button style={styles.button} disabled={loading}>
          {loading ? "נרשם..." : "הרשמה"}
        </button>

        <p>
          כבר רשומים?
          <Link to="/login"> התחברות</Link>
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
  }
};
