import React, { useState } from "react";
import { useNavigate } from "react-router-dom";

export default function InitialPreferences() {
  const navigate = useNavigate();

  const [preferences, setPreferences] = useState({
    pace: "בינוני",
    interests: [],
    transport: "רכב",
    budget: "בינוני",
    accessibility: "ללא דרישות מיוחדות"
  });

  const interestsList = [
    "טבע ונופים",
    "היסטוריה",
    "תרבות",
    "אוכל",
    "אטרקציות",
    "קניות"
  ];

  const toggleInterest = (interest) => {
    setPreferences((prev) => ({
      ...prev,
      interests: prev.interests.includes(interest)
        ? prev.interests.filter((item) => item !== interest)
        : [...prev.interests, interest]
    }));
  };

  const updateField = (field, value) => {
    setPreferences((prev) => ({
      ...prev,
      [field]: value
    }));
  };

  const handleContinue = () => {
    sessionStorage.setItem(
      "preferences",
      JSON.stringify(preferences)
    );
    navigate("/home");
  };

  return (
    <div style={styles.page}>
      <div style={styles.card}>
        <h1>העדפות הטיול שלכם</h1>
        <p>נרצה להתאים לכם טיולים לפי ההעדפות האישיות שלכם</p>

        <label>קצב הטיול</label>
        <select
          style={styles.input}
          value={preferences.pace}
          onChange={(e) => updateField("pace", e.target.value)}
        >
          <option>רגוע</option>
          <option>בינוני</option>
          <option>אינטנסיבי</option>
        </select>

        <label>תחומי עניין</label>
        <div style={styles.interests}>
          {interestsList.map((interest) => (
            <label key={interest}>
              <input
                type="checkbox"
                checked={preferences.interests.includes(interest)}
                onChange={() => toggleInterest(interest)}
              />
              {" "}{interest}
            </label>
          ))}
        </div>

        <label>אמצעי תחבורה</label>
        <select
          style={styles.input}
          value={preferences.transport}
          onChange={(e) => updateField("transport", e.target.value)}
        >
          <option>רכב</option>
          <option>תחבורה ציבורית</option>
          <option>הליכה</option>
          <option>אופניים</option>
        </select>

        <label>תקציב מועדף</label>
        <select
          style={styles.input}
          value={preferences.budget}
          onChange={(e) => updateField("budget", e.target.value)}
        >
          <option>נמוך</option>
          <option>בינוני</option>
          <option>גבוה</option>
        </select>

        <label>נגישות</label>
        <select
          style={styles.input}
          value={preferences.accessibility}
          onChange={(e) => updateField("accessibility", e.target.value)}
        >
          <option>ללא דרישות מיוחדות</option>
          <option>נגישות לכיסאות גלגלים</option>
          <option>מסלולים קלים</option>
        </select>

        <button style={styles.button} onClick={handleContinue}>
          שמירת העדפות והמשך
        </button>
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
    padding: "30px",
    direction: "rtl",
    fontFamily: "Arial"
  },
  card: {
    background: "white",
    width: "450px",
    maxWidth: "100%",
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
  interests: {
    display: "grid",
    gridTemplateColumns: "1fr 1fr",
    gap: "12px",
    margin: "15px 0 20px"
  },
  button: {
    width: "100%",
    padding: "14px",
    background: "#2563eb",
    color: "white",
    border: "none",
    borderRadius: "7px",
    cursor: "pointer",
    marginTop: "15px"
  }
};