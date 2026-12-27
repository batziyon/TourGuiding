import React, { useState, useEffect } from "react";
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

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    const user = JSON.parse(sessionStorage.getItem("user") || "{}");

    if (!user.token) {
      return;
    }

    fetch("http://localhost:8000/api/preferences", {
      headers: { Authorization: "Bearer " + user.token }
    })
      .then((response) => response.json())
      .then((data) => {
        if (data && data.preferences) {
          const loaded = data.preferences;
          setPreferences({
            pace: loaded.pace || "בינוני",
            interests: Array.isArray(loaded.interests) ? loaded.interests : [],
            transport: loaded.transport || "רכב",
            budget: loaded.budget || "בינוני",
            accessibility: loaded.accessibility || "ללא דרישות מיוחדות"
          });
        }
      })
      .catch(() => {});
  }, []);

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

  const handleContinue = async () => {
    setError("");
    setSuccess("");

    const user = JSON.parse(sessionStorage.getItem("user") || "{}");

    if (!user.token) {
      setError("נדרשת התחברות מחדש");
      return;
    }

    try {
      const response = await fetch("http://localhost:8000/api/preferences", {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          Authorization: "Bearer " + user.token
        },
        body: JSON.stringify(preferences)
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "שמירת ההעדפות נכשלה");
      }

      sessionStorage.setItem("preferences", JSON.stringify(preferences));

      setSuccess("ההעדפות נשמרו בהצלחה");
      navigate("/home");
    } catch (err) {
      setError(err.message || "שגיאה בשמירת ההעדפות");
    }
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

        {error && <p style={{ color: "red" }}>{error}</p>}
        {success && <p style={{ color: "green" }}>{success}</p>}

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