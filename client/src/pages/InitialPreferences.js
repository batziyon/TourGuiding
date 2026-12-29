import React, { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../auth";

const API_BASE = process.env.REACT_APP_API_URL || "http://localhost:8000";
const MAX_INTERESTS = 5;

const DEFAULT_PREFERENCES = {
  tripType: "עצמאי",
  difficulty: "בינוני",
  pace: "בינוני",
  interests: [],
  transport: "רכב",
  budget: "בינוני",
  accessibility: "ללא דרישות מיוחדות"
};

export default function InitialPreferences() {
  const navigate = useNavigate();

  const [preferences, setPreferences] = useState(DEFAULT_PREFERENCES);
  const [ready, setReady] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api("/preferences")
      .then((data) => {
        setPreferences((prev) => ({
          ...prev,
          ...(data || {}),
          interests: Array.isArray(data?.interests) ? data.interests : prev.interests
        }));
        setReady(true);
      })
      .catch((err) => {
        setError(err.message);
        setReady(true);
      });
  }, []);

  const interestsList = [
    "טבע ונופים",
    "היסטוריה",
    "תרבות",
    "אוכל",
    "אטרקציות",
    "קניות",
    "ארכיאולוגיה",
    "נקודות תצפית",
    "משפחות וילדים",
    "חיי לילה וברים"
  ];

  const toggleInterest = (interest) => {
    setError("");
    setPreferences((prev) => {
      const exists = prev.interests.includes(interest);
      if (exists) {
        return {
          ...prev,
          interests: prev.interests.filter((item) => item !== interest)
        };
      }
      if (prev.interests.length >= MAX_INTERESTS) {
        setError(`ניתן לבחור עד ${MAX_INTERESTS} תחומי עניין בלבד.`);
        return prev;
      }
      return {
        ...prev,
        interests: [...prev.interests, interest]
      };
    });
  };

  const updateField = (field, value) => {
    setError("");
    setPreferences((prev) => ({
      ...prev,
      [field]: value
    }));
  };

  const handleContinue = async () => {
    if (preferences.interests.length < 1 || preferences.interests.length > MAX_INTERESTS) {
      setError(`יש לבחור בין תחום עניין אחד ל-${MAX_INTERESTS}.`);
      return;
    }

    setSaving(true);
    setError("");

    const token =
      sessionStorage.getItem("token") || localStorage.getItem("token");

    try {
      const res = await fetch(`${API_BASE}/api/users/me/preferences`, {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {})
        },
        body: JSON.stringify(preferences)
      });

      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || `שגיאת שרת (${res.status})`);
      }

      const savedData = await res.json().catch(() => null);
      const row = Array.isArray(savedData?.data) ? savedData.data[0] : savedData;
      const toStore = {
        ...DEFAULT_PREFERENCES,
        tripType: row?.tripType ?? preferences.tripType,
        difficulty: row?.difficulty ?? preferences.difficulty,
        pace: row?.pace ?? preferences.pace,
        interests: Array.isArray(row?.interests)
          ? row.interests
          : preferences.interests,
        transport: row?.transport ?? preferences.transport,
        budget: row?.budget ?? preferences.budget,
        accessibility: row?.accessibility ?? preferences.accessibility
      };

      sessionStorage.setItem("preferences", JSON.stringify(toStore));
      navigate("/home");
    } catch (err) {
      setError(`השמירה בשרת נכשלה: ${err.message}`);
    } finally {
      setSaving(false);
    }
  };

  if (!ready) return <p role="status">{error || "טוען העדפות..."}</p>;

  return (
    <div style={styles.page}>
      <div style={styles.card}>
        <h1>העדפות הטיול שלכם</h1>
        <p>נרצה להתאים לכם טיולים לפי ההעדפות האישיות שלכם</p>

        <label>סוג הטיול</label>
        <select
          style={styles.input}
          value={preferences.tripType}
          disabled={saving}
          onChange={(e) => updateField("tripType", e.target.value)}
        >
          {["עצמאי", "זוגי", "משפחתי", "קבוצתי"].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>

        <label>רמת קושי</label>
        <select
          style={styles.input}
          value={preferences.difficulty}
          disabled={saving}
          onChange={(e) => updateField("difficulty", e.target.value)}
        >
          {["קל", "בינוני", "קשה"].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>

        <label>קצב הטיול</label>
        <select
          style={styles.input}
          value={preferences.pace}
          disabled={saving}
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
                disabled={saving}
                onChange={() => toggleInterest(interest)}
              />
              {" "}
              {interest}
            </label>
          ))}
        </div>

        <label>אמצעי תחבורה</label>
        <select
          style={styles.input}
          value={preferences.transport}
          disabled={saving}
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
          disabled={saving}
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
          disabled={saving}
          onChange={(e) => updateField("accessibility", e.target.value)}
        >
          <option>ללא דרישות מיוחדות</option>
          <option>נגישות לכיסאות גלגלים</option>
          <option>מסלולים קלים</option>
        </select>

        {error && (
          <p role="alert" style={styles.error}>
            {error}
          </p>
        )}

        <button style={styles.button} onClick={handleContinue} disabled={saving}>
          {saving ? "שומר..." : "שמירת העדפות והמשך"}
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
  error: {
    color: "#b91c1c",
    marginTop: "8px",
    fontSize: "14px"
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
