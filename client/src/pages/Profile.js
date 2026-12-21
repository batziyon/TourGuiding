import React, { useState } from "react";
import { Link } from "react-router-dom";

export default function Profile() {
  const user = JSON.parse(sessionStorage.getItem("user") || "{}");

  const [preferences, setPreferences] = useState(
    JSON.parse(sessionStorage.getItem("preferences") || "{}")
  );

  const updatePreference = (field, value) => {
    setPreferences((prev) => ({
      ...prev,
      [field]: value
    }));
  };

  const saveChanges = () => {
    sessionStorage.setItem(
      "preferences",
      JSON.stringify(preferences)
    );
    alert("ההעדפות נשמרו בהצלחה");
  };

  return (
    <div style={styles.page}>
      <div style={styles.card}>
        <h1>הפרופיל האישי שלי</h1>

        <p><strong>שם:</strong> {user.fullName || "לא הוזן"}</p>
        <p><strong>אימייל:</strong> {user.email || "לא הוזן"}</p>

        <h3>העדפות הטיול שלי</h3>

        <label>קצב הטיול</label>
        <select
          style={styles.input}
          value={preferences.pace || "בינוני"}
          onChange={(e) => updatePreference("pace", e.target.value)}
        >
          <option>רגוע</option>
          <option>בינוני</option>
          <option>אינטנסיבי</option>
        </select>

        <label>תקציב</label>
        <select
          style={styles.input}
          value={preferences.budget || "בינוני"}
          onChange={(e) => updatePreference("budget", e.target.value)}
        >
          <option>נמוך</option>
          <option>בינוני</option>
          <option>גבוה</option>
        </select>

        <button style={styles.button} onClick={saveChanges}>
          שמירת שינויים
        </button>

        <p><Link to="/home">חזרה למסך הבית</Link></p>
      </div>
    </div>
  );
}

const styles = {
  page: {
    minHeight: "100vh",
    background: "#f4f7fb",
    display: "flex",
    justifyContent: "center",
    alignItems: "center",
    direction: "rtl",
    fontFamily: "Arial"
  },
  card: {
    background: "white",
    width: "400px",
    maxWidth: "90%",
    padding: "35px",
    borderRadius: "15px",
    boxShadow: "0 4px 20px #0001"
  },
  input: {
    width: "100%",
    boxSizing: "border-box",
    padding: "12px",
    margin: "10px 0 20px",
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