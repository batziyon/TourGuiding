import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

export default function Login() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  const handleLogin = async (e) => {
    e.preventDefault();

    try {
      const response = await fetch("http://localhost:8000/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password })
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "פרטי התחברות שגויים");
      }

      sessionStorage.setItem("user", JSON.stringify({
        userId: data.user_id,
        fullName: data.full_name || "",
        email: data.email || "",
        token: data.token
      }));

      try {
        const prefsResponse = await fetch(
          "http://localhost:8000/api/preferences",
          {
            headers: { Authorization: "Bearer " + data.token }
          }
        );

        const prefsData = await prefsResponse.json();

        if (prefsResponse.ok && prefsData.preferences) {
          navigate("/home");
        } else {
          navigate("/preferences");
        }
      } catch (prefsErr) {
        navigate("/preferences");
      }
    } catch (err) {
      setError(err.message || "שגיאה בהתחברות");
    }
  };

  return (
    <div style={styles.page}>
      <form style={styles.card} onSubmit={handleLogin}>
        <h1>ברוכים הבאים</h1>
        <p>התחברות למערכת TourGuiding</p>

        <input
          style={styles.input}
          type="email"
          placeholder="כתובת אימייל"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />

        <input
          style={styles.input}
          type="password"
          placeholder="סיסמה"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />

        {error && <p style={{ color: "red" }}>{error}</p>}

        <button style={styles.button}>התחברות</button>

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
  }
};