import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";

const API_BASE = process.env.REACT_APP_API_URL || "http://localhost:8000";

const DEFAULT_PREFERENCES = {
  pace: "בינוני",
  interests: [],
  transport: "רכב",
  budget: "בינוני",
  accessibility: "ללא דרישות מיוחדות"
};

export default function Profile() {
  const user = JSON.parse(sessionStorage.getItem("user") || "{}");

  const [preferences, setPreferences] = useState(() => ({
    ...DEFAULT_PREFERENCES,
    ...JSON.parse(sessionStorage.getItem("preferences") || "{}")
  }));
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");

  useEffect(() => {
    let active = true;

    async function loadPreferences() {
      try {
        const res = await fetch(`${API_BASE}/api/users/me/preferences`);
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        const data = await res.json();
        if (!active) return;

        const merged = {
          ...DEFAULT_PREFERENCES,
          pace: data.pace ?? DEFAULT_PREFERENCES.pace,
          interests: Array.isArray(data.interests) ? data.interests : DEFAULT_PREFERENCES.interests,
          transport: data.transport ?? DEFAULT_PREFERENCES.transport,
          budget: data.budget ?? DEFAULT_PREFERENCES.budget,
          accessibility: data.accessibility ?? DEFAULT_PREFERENCES.accessibility
        };

        setPreferences(merged);
        sessionStorage.setItem("preferences", JSON.stringify(merged));
      } catch (err) {
        if (active) {
          setStatusMsg("לא הצלחנו לטעון העדפות מהשרת, מוצג גיבוי מקומי");
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    loadPreferences();
    return () => {
      active = false;
    };
  }, []);

  const updatePreference = (field, value) => {
    setPreferences((prev) => ({
      ...prev,
      [field]: value
    }));
  };

  const saveChanges = async () => {
    setSaving(true);
    setStatusMsg("");

    const payload = {
      pace: preferences.pace || DEFAULT_PREFERENCES.pace,
      interests:
        Array.isArray(preferences.interests) && preferences.interests.length > 0
          ? preferences.interests
          : ["טבע ונופים"],
      transport: preferences.transport || DEFAULT_PREFERENCES.transport,
      budget: preferences.budget || DEFAULT_PREFERENCES.budget,
      accessibility: preferences.accessibility || DEFAULT_PREFERENCES.accessibility
    };

    try {
      const res = await fetch(`${API_BASE}/api/users/me/preferences`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });

      if (!res.ok) {
        const errText = await res.text();
        throw new Error(errText || `HTTP ${res.status}`);
      }

      setPreferences(payload);
      sessionStorage.setItem("preferences", JSON.stringify(payload));
      setStatusMsg("ההעדפות נשמרו בשרת בהצלחה");
    } catch (err) {
      setStatusMsg("שגיאה בשמירת ההעדפות לשרת");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div style={styles.page}>
      <div style={styles.card}>
        <h1>הפרופיל האישי שלי</h1>

        <p><strong>שם:</strong> {user.fullName || "לא הוזן"}</p>
        <p><strong>אימייל:</strong> {user.email || "לא הוזן"}</p>

        <h3>העדפות הטיול שלי</h3>

        {loading ? (
          <p>טוען העדפות...</p>
        ) : (
          <>
            <label>קצב הטיול</label>
            <select
              style={styles.input}
              value={preferences.pace}
              onChange={(e) => updatePreference("pace", e.target.value)}
            >
              <option>רגוע</option>
              <option>בינוני</option>
              <option>אינטנסיבי</option>
            </select>

            <label>תקציב</label>
            <select
              style={styles.input}
              value={preferences.budget}
              onChange={(e) => updatePreference("budget", e.target.value)}
            >
              <option>נמוך</option>
              <option>בינוני</option>
              <option>גבוה</option>
            </select>

            <button
              style={styles.button}
              onClick={saveChanges}
              disabled={saving}
            >
              {saving ? "שומר..." : "שמירת שינויים"}
            </button>
          </>
        )}

        {statusMsg && <p style={styles.status}>{statusMsg}</p>}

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
  },
  status: {
    marginTop: "12px",
    fontSize: "14px"
  }
};
