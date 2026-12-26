import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

const API_BASE = process.env.REACT_APP_API_URL || "http://localhost:8000";

const DEFAULT_PREFERENCES = {
  pace: "בינוני",
  interests: [],
  transport: "רכב",
  budget: "בינוני",
  accessibility: "ללא דרישות מיוחדות"
};

function normalizePreferences(raw) {
  return {
    pace: raw?.pace ?? DEFAULT_PREFERENCES.pace,
    interests: Array.isArray(raw?.interests) ? raw.interests : DEFAULT_PREFERENCES.interests,
    transport: raw?.transport ?? DEFAULT_PREFERENCES.transport,
    budget: raw?.budget ?? DEFAULT_PREFERENCES.budget,
    accessibility: raw?.accessibility ?? DEFAULT_PREFERENCES.accessibility
  };
}

export default function Home() {
  const navigate = useNavigate();

  const user = JSON.parse(sessionStorage.getItem("user") || "{}");

  const [savedPreferences, setSavedPreferences] = useState(() => {
    const cached = JSON.parse(sessionStorage.getItem("preferences") || "null");
    return cached ? normalizePreferences(cached) : DEFAULT_PREFERENCES;
  });
  const [loadingPrefs, setLoadingPrefs] = useState(true);
  const [prefsNotice, setPrefsNotice] = useState("");

  const [showPlanner, setShowPlanner] = useState(false);
  const [tripDraft, setTripDraft] = useState({
    destination: "",
    days: 3,
    pace: savedPreferences.pace,
    budget: savedPreferences.budget,
    transport: savedPreferences.transport,
    accessibility: savedPreferences.accessibility,
    interestsText: savedPreferences.interests.join(", ")
  });
  const [plannerMessage, setPlannerMessage] = useState("");

  useEffect(() => {
    let active = true;

    async function loadPreferences() {
      const token =
        sessionStorage.getItem("token") || localStorage.getItem("token");

      try {
        const res = await fetch(`${API_BASE}/api/users/me/preferences`, {
          headers: token ? { Authorization: `Bearer ${token}` } : {}
        });

        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }

        const data = await res.json();
        if (!active) return;

        const row = Array.isArray(data?.data) ? data.data[0] : data;
        const normalized = normalizePreferences(row);

        setSavedPreferences(normalized);
        sessionStorage.setItem("preferences", JSON.stringify(normalized));
        setPrefsNotice("");
      } catch (err) {
        if (active) {
          setPrefsNotice("נטענו העדפות גיבוי מקומיות (השרת לא החזיר רשומה פעילה)");
        }
      } finally {
        if (active) setLoadingPrefs(false);
      }
    }

    loadPreferences();
    return () => {
      active = false;
    };
  }, []);

  const openPlannerWithDefaults = () => {
    setPlannerMessage("");
    setTripDraft((prev) => ({
      destination: prev.destination,
      days: prev.days || 3,
      pace: savedPreferences.pace,
      budget: savedPreferences.budget,
      transport: savedPreferences.transport,
      accessibility: savedPreferences.accessibility,
      interestsText: savedPreferences.interests.join(", ")
    }));
    setShowPlanner(true);
  };

  const handlePlannerSubmit = (e) => {
    e.preventDefault();
    if (!tripDraft.destination.trim()) {
      setPlannerMessage("יש להזין יעד לטיול.");
      return;
    }

    setPlannerMessage(
      `טיוטת טיול ל-${tripDraft.destination.trim()} (${tripDraft.days} ימים) מוכנה עם ברירות המחדל: ${tripDraft.pace}, ${tripDraft.transport}, תקציב ${tripDraft.budget}.`
    );
  };

  const logout = () => {
    sessionStorage.clear();
    navigate("/login");
  };

  return (
    <div style={styles.page}>
      <header style={styles.header}>
        <h2>TourGuiding</h2>
        <nav>
          <Link to="/profile">הפרופיל שלי</Link>
          {" | "}
          <button onClick={logout} style={styles.logout}>
            התנתקות
          </button>
        </nav>
      </header>

      <main style={styles.content}>
        <h1>שלום {user.fullName || user.email || "אורח"}!</h1>
        <p>ברוכים הבאים ל-TourGuiding</p>

        <section style={styles.prefsBanner}>
          <strong>ברירות מחדל לתכנון טיולים:</strong>{" "}
          {loadingPrefs ? (
            <span>טוען...</span>
          ) : (
            <span>
              קצב: {savedPreferences.pace} | תחבורה: {savedPreferences.transport} | תקציב:{" "}
              {savedPreferences.budget} | תחומי עניין:{" "}
              {savedPreferences.interests.length > 0
                ? savedPreferences.interests.join(", ")
                : "לא נבחרו"}
            </span>
          )}
          {prefsNotice && <div style={styles.notice}>{prefsNotice}</div>}
        </section>

        <div style={styles.grid}>
          <div style={styles.tile}>
            <h3>תכנון טיול חדש</h3>
            <p>צרו מסלול טיול מותאם אישית</p>
            <button style={styles.button} onClick={openPlannerWithDefaults}>
              לתכנון טיול
            </button>
          </div>

          <div style={styles.tile}>
            <h3>המסלולים שלי</h3>
            <p>צפו במסלולים ששמרתם</p>
            <button style={styles.button}>המסלולים שלי</button>
          </div>

          <div style={styles.tile}>
            <h3>העדפות אישיות</h3>
            <p>עדכנו את העדפות הטיול שלכם</p>
            <Link to="/profile">לפרופיל שלי</Link>
          </div>
        </div>

        {showPlanner && (
          <form style={styles.plannerCard} onSubmit={handlePlannerSubmit}>
            <h3>הגדרות טיול (מאותחלות מההעדפות השמורות)</h3>

            <label style={styles.label}>יעד</label>
            <input
              style={styles.input}
              placeholder="למשל: ירושלים / הצפון"
              value={tripDraft.destination}
              onChange={(e) =>
                setTripDraft((prev) => ({ ...prev, destination: e.target.value }))
              }
            />

            <label style={styles.label}>מספר ימים</label>
            <input
              type="number"
              min={1}
              max={30}
              style={styles.input}
              value={tripDraft.days}
              onChange={(e) =>
                setTripDraft((prev) => ({ ...prev, days: Number(e.target.value) || 1 }))
              }
            />

            <div style={styles.twoCols}>
              <div>
                <label style={styles.label}>קצב</label>
                <select
                  style={styles.input}
                  value={tripDraft.pace}
                  onChange={(e) =>
                    setTripDraft((prev) => ({ ...prev, pace: e.target.value }))
                  }
                >
                  <option>רגוע</option>
                  <option>בינוני</option>
                  <option>אינטנסיבי</option>
                </select>
              </div>

              <div>
                <label style={styles.label}>תקציב</label>
                <select
                  style={styles.input}
                  value={tripDraft.budget}
                  onChange={(e) =>
                    setTripDraft((prev) => ({ ...prev, budget: e.target.value }))
                  }
                >
                  <option>נמוך</option>
                  <option>בינוני</option>
                  <option>גבוה</option>
                </select>
              </div>
            </div>

            <label style={styles.label}>תחבורה</label>
            <input
              style={styles.input}
              value={tripDraft.transport}
              onChange={(e) =>
                setTripDraft((prev) => ({ ...prev, transport: e.target.value }))
              }
            />

            <label style={styles.label}>נגישות</label>
            <input
              style={styles.input}
              value={tripDraft.accessibility}
              onChange={(e) =>
                setTripDraft((prev) => ({ ...prev, accessibility: e.target.value }))
              }
            />

            <label style={styles.label}>תחומי עניין לטיול זה</label>
            <input
              style={styles.input}
              value={tripDraft.interestsText}
              onChange={(e) =>
                setTripDraft((prev) => ({ ...prev, interestsText: e.target.value }))
              }
            />

            <div style={styles.actionsRow}>
              <button type="submit" style={styles.button}>
                אישור טיוטת טיול
              </button>
              <button
                type="button"
                style={styles.secondaryButton}
                onClick={() => setShowPlanner(false)}
              >
                סגירה
              </button>
            </div>

            {plannerMessage && <p style={styles.plannerMsg}>{plannerMessage}</p>}
          </form>
        )}
      </main>
    </div>
  );
}

const styles = {
  page: {
    minHeight: "100vh",
    background: "#f4f7fb",
    direction: "rtl",
    fontFamily: "Arial"
  },
  header: {
    background: "white",
    padding: "20px 40px",
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center"
  },
  content: {
    padding: "50px",
    textAlign: "center"
  },
  prefsBanner: {
    background: "white",
    maxWidth: "820px",
    margin: "24px auto 0",
    padding: "16px 24px",
    borderRadius: "10px",
    boxShadow: "0 2px 10px #0001",
    fontSize: "15px"
  },
  notice: {
    marginTop: "6px",
    fontSize: "13px",
    color: "#6b7280"
  },
  grid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
    gap: "20px",
    marginTop: "32px"
  },
  tile: {
    background: "white",
    padding: "30px",
    borderRadius: "12px",
    boxShadow: "0 4px 15px #0001"
  },
  plannerCard: {
    background: "white",
    maxWidth: "600px",
    margin: "32px auto 0",
    padding: "28px",
    borderRadius: "12px",
    boxShadow: "0 4px 18px #0001",
    textAlign: "right"
  },
  twoCols: {
    display: "grid",
    gridTemplateColumns: "1fr 1fr",
    gap: "14px"
  },
  label: {
    display: "block",
    fontSize: "14px",
    fontWeight: "bold",
    marginBottom: "4px"
  },
  input: {
    width: "100%",
    boxSizing: "border-box",
    padding: "10px 12px",
    marginBottom: "14px",
    border: "1px solid #ddd",
    borderRadius: "7px"
  },
  actionsRow: {
    display: "flex",
    gap: "12px",
    marginTop: "8px"
  },
  button: {
    background: "#2563eb",
    color: "white",
    border: "none",
    padding: "12px 20px",
    borderRadius: "7px",
    cursor: "pointer"
  },
  secondaryButton: {
    background: "#e5e7eb",
    color: "#111827",
    border: "none",
    padding: "12px 20px",
    borderRadius: "7px",
    cursor: "pointer"
  },
  plannerMsg: {
    marginTop: "14px",
    color: "#1d4ed8",
    fontSize: "14px"
  },
  logout: {
    border: "none",
    background: "none",
    color: "#2563eb",
    cursor: "pointer"
  }
};
