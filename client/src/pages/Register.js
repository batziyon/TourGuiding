import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

export default function Register() {
  const navigate = useNavigate();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  const handleRegister = async (e) => {
    e.preventDefault();
    setError("");

    const trimmedName = fullName.trim();

    if (!trimmedName) {
      setError("יש להזין שם מלא");
      return;
    }

    const nameWords = trimmedName.split(/\s+/);

    if (nameWords.length < 2) {
      setError("השם המלא חייב להכיל לפחות שתי מילים (שם פרטי ושם משפחה)");
      return;
    }

    if (!email.trim() || !password) {
      setError("יש למלא את כל השדות");
      return;
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      setError("כתובת אימייל לא תקינה");
      return;
    }

    if (password.length < 8) {
      setError("הסיסמה חייבת להכיל לפחות 8 תווים");
      return;
    }

    try {
      const response = await fetch("http://localhost:8000/api/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          full_name: nameWords.join(" "),
          email: email.trim().toLowerCase(),
          password: password
        })
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "ההרשמה נכשלה, נסו שוב");
      }

      sessionStorage.setItem("user", JSON.stringify({
        fullName: nameWords.join(" "),
        email: email.trim().toLowerCase(),
        userId: data.user_id,
        token: data.token
      }));

      navigate("/preferences");
    } catch (err) {
      setError(err.message || "שגיאה בהרשמה");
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
          onChange={(e) => setFullName(e.target.value)}
        />

        <input
          style={styles.input}
          type="email"
          placeholder="כתובת אימייל"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />

        <input
          style={styles.input}
          type="password"
          placeholder="סיסמה (לפחות 8 תווים)"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />

        {error && <p style={{ color: "red" }}>{error}</p>}

        <button style={styles.button}>הרשמה</button>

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