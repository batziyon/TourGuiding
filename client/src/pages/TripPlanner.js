import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, clearSession, getUser } from "../auth";

const API_BASE_URL = process.env.REACT_APP_API_URL || "http://localhost:8000";

const INTEREST_OPTIONS = [
  "טבע ונוף",
  "היסטוריה ותרבות",
  "אוכל ומסעדות",
  "קניות",
  "אטרקציות למשפחות",
  "אמנות ומוזיאונים",
];

export default function TripPlanner() {
  const [destination, setDestination] = useState("");
  const [durationValue, setDurationValue] = useState(1);
  const [durationUnit, setDurationUnit] = useState("days");
  const [startTime, setStartTime] = useState("09:00");

  const [useProfilePrefs, setUseProfilePrefs] = useState(true);
  const [profilePrefs, setProfilePrefs] = useState({
    interests: [],
    trip_type: "עצמאי",
    difficulty: "בינוני",
    transport: "רכב",
    pace: "בינוני",
    budget: "בינוני",
  });
  const [tempPrefs, setTempPrefs] = useState({
    interests: [],
    trip_type: "עצמאי",
    difficulty: "בינוני",
    transport: "רכב",
    pace: "בינוני",
    budget: "בינוני",
  });

  const [isLoading, setIsLoading] = useState(false);
  const [preferencesReady, setPreferencesReady] = useState(false);
  const [error, setError] = useState("");
  const [planResult, setPlanResult] = useState(null);
  const [selectedStopOrder, setSelectedStopOrder] = useState(null);

  const getToken = () =>
    getUser()?.token || "";

  useEffect(() => {
    const fetchPreferences = async () => {
      const token = getToken();
      if (!token) { clearSession(); window.location.replace("/login"); return; }
      try {
        const data = await api("/preferences");
        {
          let draft;
          try { draft = JSON.parse(sessionStorage.getItem("tripDraft") || "null"); } catch {}
          const prefs = draft?.preferences || data;
          const normalized = {...prefs, trip_type: prefs.tripType || prefs.trip_type || "עצמאי"};
          setProfilePrefs(normalized);
          setTempPrefs(normalized);
          setPreferencesReady(true);
        }
      } catch (err) {
        setError(err.message);
      }
    };
    fetchPreferences();
  }, []);

  const toggleInterest = (interest) => {
    setTempPrefs((prev) => {
      const exists = prev.interests.includes(interest);
      return {
        ...prev,
        interests: exists
          ? prev.interests.filter((i) => i !== interest)
          : [...prev.interests, interest],
      };
    });
  };
    const handlePlanTrip = async (e) => {
    if (e) e.preventDefault();
    if (!preferencesReady) { setError("יש לטעון את העדפות המשתמש לפני תכנון הטיול."); return; }
    setError("");
    setPlanResult(null);         // מוחק מיד את המסלול הקודם
    setSelectedStopOrder(null);
    setError("");
    // ניקוי תוצאה קודמת כדי שלא תישאר על המסך בזמן שגיאה / חיפוש חדש
    setPlanResult(null);

    if (!destination.trim() || destination.trim().length < 2) {
      setError("נא להזין יעד לטיול (לפחות 2 תווים).");
      return;
    }
    if (!durationValue || Number(durationValue) < 1) {
      setError("נא להגדיר משך טיול תקין (לפחות 1).");
      return;
    }

    const token = getToken();
    if (!token) {
      setError("נדרשת התחברות למערכת כדי לתכנן מסלול.");
      return;
    }

    setIsLoading(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/trips/plan`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          destination: destination.trim(),
          duration_value: Number(durationValue),
          duration_unit: durationUnit,
          start_time: startTime,
          use_profile_preferences: false,
          preferences: useProfilePrefs ? profilePrefs : tempPrefs,
        }),
      });

      const data = await res.json().catch(() => ({}));
      if (res.status === 401) {
        clearSession();
        window.location.replace("/login");
        throw new Error("פג תוקף ההתחברות (השרת הופעל מחדש). נא להתחבר שוב.");
      }
      if (!res.ok) {
        throw new Error(data.detail || "אירעה שגיאה ביצירת המסלול. אנא נסי שוב.");
      }

      setPlanResult(data);
      setSelectedStopOrder(data.stops?.[0]?.order || null);
    } catch (err) {
      if (err.message === "Failed to fetch") {
        setError("לא ניתן להתחבר לשרת כרגע. ודאי שהשרת פועל ונסי שוב.");
      } else {
        setError(err.message || "כשל בתקשורת עם השרת.");
      }
    } finally {
      setIsLoading(false);
    }
  };

  const selectedStop =
    planResult?.stops?.find((s) => s.order === selectedStopOrder) ||
    planResult?.stops?.[0];

  return (
    <div style={styles.page}>
      <div style={styles.container}>
        <div style={styles.header}>
          <h1>תכנון מסלול טיול עם AI</h1>
          <Link to="/home" style={styles.backLink}>
            חזרה למסך הבית
          </Link>
        </div>

        <form style={styles.card} onSubmit={handlePlanTrip}>
          <div style={styles.row}>
            <div style={styles.col}>
              <label>יעד הטיול *</label>
              <input
                type="text"
                style={styles.input}
                placeholder="לדוגמה: ירושלים, רומא, פריז..."
                value={destination}
                onChange={(e) => setDestination(e.target.value)}
                disabled={isLoading}
              />
            </div>

            <div style={{ ...styles.col, maxWidth: "160px" }}>
              <label>משך *</label>
              <input
                type="number"
                min="1"
                max="30"
                style={styles.input}
                value={durationValue}
                onChange={(e) => setDurationValue(e.target.value)}
                disabled={isLoading}
              />
            </div>

            <div style={{ ...styles.col, maxWidth: "160px" }}>
              <label>יחידה</label>
              <select
                style={styles.input}
                value={durationUnit}
                onChange={(e) => setDurationUnit(e.target.value)}
                disabled={isLoading}
              >
                <option value="days">ימים</option>
                <option value="hours">שעות</option>
              </select>
            </div>

            <div style={{ ...styles.col, maxWidth: "150px" }}>
              <label>שעת התחלה</label>
              <input
                type="time"
                style={styles.input}
                value={startTime}
                onChange={(e) => setStartTime(e.target.value)}
                disabled={isLoading}
              />
            </div>
          </div>

          <div style={styles.prefsBox}>
            <div style={styles.radioRow}>
              <label style={styles.radioLabel}>
                <input
                  type="radio"
                  checked={useProfilePrefs}
                  onChange={() => setUseProfilePrefs(true)}
                />
                שימוש בהעדפות הקבועות מהפרופיל
              </label>
              <label style={styles.radioLabel}>
                <input
                  type="radio"
                  checked={!useProfilePrefs}
                  onChange={() => setUseProfilePrefs(false)}
                />
                עריכה זמנית לטיול הנוכחי בלבד (לא דורס את הפרופיל)
              </label>
            </div>

            {useProfilePrefs ? (
              <p style={styles.prefsSummary}>
                <strong>סוג:</strong> {profilePrefs.trip_type} |{" "}
                <strong>קושי:</strong> {profilePrefs.difficulty} |{" "}
                <strong>תחבורה:</strong> {profilePrefs.transport} |{" "}
                <strong>עניין:</strong>{" "}
                {profilePrefs.interests?.length
                  ? profilePrefs.interests.join(", ")
                  : "כללי"}
              </p>
            ) : (
              <div>
                <div style={styles.row}>
                  <div style={styles.col}>
                    <label>סוג הטיול</label>
                    <select
                      style={styles.input}
                      value={tempPrefs.trip_type}
                      onChange={(e) =>
                        setTempPrefs((p) => ({ ...p, trip_type: e.target.value }))
                      }
                    >
                      <option>עצמאי</option>
                      <option>משפחתי</option>
                      <option>זוגי</option>
                      <option>קבוצתי</option>
                    </select>
                  </div>
                  <div style={styles.col}>
                    <label>רמת קושי</label>
                    <select
                      style={styles.input}
                      value={tempPrefs.difficulty}
                      onChange={(e) =>
                        setTempPrefs((p) => ({
                          ...p,
                          difficulty: e.target.value,
                        }))
                      }
                    >
                      <option>קל</option>
                      <option>בינוני</option>
                      <option>מאתגר</option>
                    </select>
                  </div>
                  <div style={styles.col}>
                    <label>תחבורה</label>
                    <select
                      style={styles.input}
                      value={tempPrefs.transport}
                      onChange={(e) =>
                        setTempPrefs((p) => ({ ...p, transport: e.target.value }))
                      }
                    >
                      <option>רכב</option>
                      <option>הליכה</option>
                      <option>תחבורה ציבורית</option>
                      <option>אופניים</option>
                    </select>
                  </div>
                </div>

                <label>תחומי עניין זמניים:</label>
                <div style={styles.chips}>
                  {INTEREST_OPTIONS.map((item) => {
                    const active = tempPrefs.interests.includes(item);
                    return (
                      <button
                        type="button"
                        key={item}
                        onClick={() => toggleInterest(item)}
                        style={{
                          ...styles.chip,
                          background: active ? "#2563eb" : "#e5e7eb",
                          color: active ? "#fff" : "#1f2937",
                        }}
                      >
                        {item}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
          </div>

          {error && (
            <div style={styles.errorBox}>
              <span>{error}</span>
              <button
                type="button"
                style={styles.retryBtn}
                onClick={handlePlanTrip}
                disabled={isLoading}
              >
                ניסיון חוזר
              </button>
            </div>
          )}

          <button style={styles.button} disabled={isLoading || !preferencesReady}>
            {isLoading ? "בונה עבורך מסלול חכם..." : "צור מסלול טיול"}
          </button>
        </form>

        {planResult && (
          <div style={styles.resultsGrid}>
            <div style={styles.card}>
              <h2>
                לוח זמנים – {planResult.destination} ({planResult.transport})
              </h2>

              {planResult.availability_warning && (
                <div style={styles.warningBox}>
                  {planResult.availability_warning}
                </div>
              )}

              <div style={styles.timeline}>
                {planResult.stops.map((stop) => {
                  const isActive = stop.order === selectedStopOrder;
                  return (
                    <div
                      key={stop.order}
                      onClick={() => setSelectedStopOrder(stop.order)}
                      style={{
                        ...styles.stopCard,
                        borderColor: isActive ? "#2563eb" : "#e5e7eb",
                        background: isActive ? "#eff6ff" : "#fff",
                      }}
                    >
                      <div style={styles.stopBadge}>{stop.order}</div>
                      <div style={{ flex: 1 }}>
                        <div style={styles.stopHeader}>
                          <strong>{stop.name}</strong>
                          <span style={styles.timeBadge}>
                            יום {stop.day} • {stop.estimated_arrival}
                          </span>
                        </div>
                        <p style={styles.stopDesc}>{stop.description}</p>
                        <small style={styles.stopMeta}>
                          {stop.location_name} • משך משוער:{" "}
                          {stop.duration_minutes} דק׳
                        </small>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <div style={styles.card}>
              <h2>מפת המסלול</h2>
              {selectedStop ? (
                <div>
                  <iframe
                    title="trip-map"
                    style={styles.mapFrame}
                    src={`https://www.openstreetmap.org/export/embed.html?bbox=${
                      selectedStop.lng - 0.015
                    }%2C${selectedStop.lat - 0.015}%2C${
                      selectedStop.lng + 0.015
                    }%2C${selectedStop.lat + 0.015}&layer=mapnik&marker=${
                      selectedStop.lat
                    }%2C${selectedStop.lng}`}
                  />
                  <p style={{ marginTop: "10px", fontSize: "14px" }}>
                    <strong>תחנה נבחרת ({selectedStop.order}):</strong>{" "}
                    {selectedStop.name} ({selectedStop.estimated_arrival})
                  </p>
                </div>
              ) : (
                <p>אין תחנות להצגה על המפה.</p>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

const styles = {
  page: {
    minHeight: "100vh",
    background: "#f4f7fb",
    direction: "rtl",
    fontFamily: "Arial",
    padding: "24px",
  },
  container: { maxWidth: "1100px", margin: "0 auto" },
  header: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: "18px",
  },
  backLink: { color: "#2563eb", textDecoration: "none", fontWeight: "bold" },
  card: {
    background: "#fff",
    padding: "24px",
    borderRadius: "14px",
    boxShadow: "0 4px 18px #0001",
    marginBottom: "20px",
  },
  row: { display: "flex", gap: "12px", flexWrap: "wrap" },
  col: { flex: 1, minWidth: "140px" },
  input: {
    width: "100%",
    boxSizing: "border-box",
    padding: "10px",
    marginTop: "6px",
    marginBottom: "12px",
    border: "1px solid #d1d5db",
    borderRadius: "7px",
  },
  prefsBox: {
    background: "#f8fafc",
    padding: "14px",
    borderRadius: "10px",
    border: "1px solid #e2e8f0",
    marginBottom: "14px",
  },
  radioRow: {
    display: "flex",
    gap: "20px",
    flexWrap: "wrap",
    marginBottom: "10px",
  },
  radioLabel: { display: "flex", alignItems: "center", gap: "6px" },
  prefsSummary: { margin: 0, fontSize: "14px", color: "#334155" },
  chips: { display: "flex", gap: "8px", flexWrap: "wrap", marginTop: "8px" },
  chip: {
    border: "none",
    padding: "7px 12px",
    borderRadius: "999px",
    cursor: "pointer",
    fontSize: "13px",
  },
  button: {
    width: "100%",
    padding: "13px",
    background: "#2563eb",
    color: "#fff",
    border: "none",
    borderRadius: "8px",
    cursor: "pointer",
    fontWeight: "bold",
    fontSize: "16px",
  },
  errorBox: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    background: "#fef2f2",
    color: "#b91c1c",
    border: "1px solid #fecaca",
    padding: "10px 14px",
    borderRadius: "8px",
    marginBottom: "14px",
  },
  retryBtn: {
    background: "#b91c1c",
    color: "#fff",
    border: "none",
    padding: "6px 12px",
    borderRadius: "6px",
    cursor: "pointer",
  },
  warningBox: {
    background: "#fffbeb",
    color: "#92400e",
    border: "1px solid #fde68a",
    padding: "10px 12px",
    borderRadius: "8px",
    marginBottom: "14px",
  },
  resultsGrid: {
    display: "grid",
    gridTemplateColumns: "1.2fr 1fr",
    gap: "20px",
  },
  timeline: { display: "flex", flexDirection: "column", gap: "12px" },
  stopCard: {
    display: "flex",
    gap: "12px",
    padding: "14px",
    borderRadius: "10px",
    border: "2px solid #e5e7eb",
    cursor: "pointer",
  },
  stopBadge: {
    minWidth: "30px",
    height: "30px",
    borderRadius: "50%",
    background: "#2563eb",
    color: "#fff",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    fontWeight: "bold",
  },
  stopHeader: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    gap: "8px",
  },
  timeBadge: {
    background: "#e0f2fe",
    color: "#0369a1",
    padding: "3px 8px",
    borderRadius: "6px",
    fontSize: "12px",
    fontWeight: "bold",
  },
  stopDesc: { margin: "6px 0", fontSize: "14px", color: "#374151" },
  stopMeta: { color: "#6b7280", fontSize: "12px" },
  mapFrame: {
    width: "100%",
    height: "420px",
    border: "1px solid #e5e7eb",
    borderRadius: "10px",
  },
};
