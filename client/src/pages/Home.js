import React, { useEffect, useState } from "react";
import { api, clearSession, beginTrip } from "../auth";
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

function buildUpdatedRouteSummary(trip) {
  const interestsList =
    trip.interests && trip.interests.length > 0 ? trip.interests : ["כללי"];
  return interestsList.map((interest, idx) => ({
    order: idx + 1,
    title: `תחנת ${interest} ב${trip.destination}`,
    note: `קצב ${trip.pace} | תחבורה: ${trip.transport}`
  }));
}

export default function Home() {
  const navigate = useNavigate();

  const [user, setUser] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  // העדפות קבועות מהפרופיל / Supabase (לא משתנות כאן לעולם)
  const [savedPreferences, setSavedPreferences] = useState(() => {
    const cached = JSON.parse(sessionStorage.getItem("preferences") || "null");
    return cached ? normalizePreferences(cached) : DEFAULT_PREFERENCES;
  });
  const [loadingPrefs, setLoadingPrefs] = useState(true);
  const [prefsNotice, setPrefsNotice] = useState("");

  // תכנון טיול חדש (מאתחל תמיד מהפרופיל)
  const [showNewTripForm, setShowNewTripForm] = useState(false);
  const [newTripDraft, setNewTripDraft] = useState({
    destination: "",
    days: 3,
    pace: savedPreferences.pace,
    budget: savedPreferences.budget,
    transport: savedPreferences.transport,
    accessibility: savedPreferences.accessibility,
    interestsText: savedPreferences.interests.join(", ")
  });
  const [newTripError, setNewTripError] = useState("");

  // טיול פעיל + התאמה זמנית לטיול הנוכחי בלבד (US11 / US38)
  const [activeTrip, setActiveTrip] = useState(null);
  const [showTempEdit, setShowTempEdit] = useState(false);
  const [tempDraft, setTempDraft] = useState(null);
  const [tempError, setTempError] = useState("");
  const [routeConfirmed, setRouteConfirmed] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");

  useEffect(() => {
    api("/me")
      .then(setUser)
      .catch((err) => setError(err.message));
  }, []);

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

  const openNewTripWithProfileDefaults = () => {
    setNewTripError("");
    setStatusMessage("");
    setShowTempEdit(false);
    setNewTripDraft({
      destination: "",
      days: 3,
      pace: savedPreferences.pace,
      budget: savedPreferences.budget,
      transport: savedPreferences.transport,
      accessibility: savedPreferences.accessibility,
      interestsText: savedPreferences.interests.join(", ")
    });
    setShowNewTripForm(true);
  };

  const handleCreateTrip = (e) => {
    e.preventDefault();
    const dest = newTripDraft.destination.trim();
    if (!dest) {
      setNewTripError("יש להזין יעד לטיול.");
      return;
    }

    const interests = newTripDraft.interestsText
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    const trip = {
      destination: dest,
      days: Number(newTripDraft.days) || 1,
      pace: newTripDraft.pace,
      budget: newTripDraft.budget,
      transport: newTripDraft.transport,
      accessibility: newTripDraft.accessibility,
      interests,
      isTempModified: false
    };

    trip.stops = buildUpdatedRouteSummary(trip);
    setActiveTrip(trip);
    setRouteConfirmed(true);
    setShowNewTripForm(false);
    setStatusMessage(
      `הטיול הפעיל ל-${trip.destination} נוצר לפי ההעדפות הקבועות מהפרופיל.`
    );
  };

  const openTempEditModal = () => {
    if (!activeTrip) return;
    setTempError("");
    setTempDraft({
      days: activeTrip.days,
      pace: activeTrip.pace,
      transport: activeTrip.transport,
      interestsText: activeTrip.interests.join(", ")
    });
    setShowTempEdit(true);
  };

  const handleConfirmTempUpdate = (e) => {
    e.preventDefault();
    setTempError("");

    const parsedDays = Number(tempDraft.days);
    if (!parsedDays || parsedDays < 1 || parsedDays > 30) {
      setTempError("משך הטיול חייב להיות בין 1 ל-30 ימים. המסלול הקיים לא שונה.");
      return;
    }

    const parsedInterests = tempDraft.interestsText
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    if (parsedInterests.length === 0) {
      setTempError("יש לבחור לפחות תחום עניין אחד. המסלול הקיים לא שונה.");
      return;
    }

    const updatedTrip = {
      ...activeTrip,
      days: parsedDays,
      pace: tempDraft.pace,
      transport: tempDraft.transport,
      interests: parsedInterests,
      isTempModified: true
    };
    updatedTrip.stops = buildUpdatedRouteSummary(updatedTrip);

    setActiveTrip(updatedTrip);
    setRouteConfirmed(true);
    setShowTempEdit(false);
    setStatusMessage(
      "ההעדפות עודכנו זמנית לטיול הנוכחי בלבד. ההעדפות הקבועות בפרופיל נשארו ללא שינוי."
    );
  };

  const handleCancelTempEdit = () => {
    setTempDraft(null);
    setTempError("");
    setShowTempEdit(false);
    setStatusMessage("העדכון בוטל — המסלול הקיים נשאר ללא שינוי.");
  };

  const logout = async () => {
    setBusy(true);
    setError("");
    try {
      await api("/logout", { method: "POST" });
      clearSession();
      navigate("/login", { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const startTrip = async () => {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await beginTrip();
      navigate("/plan");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  if (!user) return <p role="status">{error || "טוען..."}</p>;

  return (
    <div style={styles.page}>
      <header style={styles.header}>
        <h2>TourGuiding</h2>
        <nav>
          <Link to="/profile">הפרופיל שלי</Link>
          {" | "}
          <button onClick={logout} disabled={busy} style={styles.logout}>
            התנתקות
          </button>
        </nav>
      </header>

      <main style={styles.content}>
        <section style={styles.hero}>
          <h1>משתמש יקר שלום, לאן נוסעים היום?</h1>
          <p>שלום {user.fullName || user.email || "אורח"}</p>
          <p>מתכנן הטיולים החכם שלכם מבוסס AI</p>
        </section>

        {error && <p role="alert">{error}</p>}
        {message && <p role="status">{message}</p>}

        <section style={styles.prefsBanner}>
          <strong>העדפות קבועות בפרופיל (ברירת מחדל לטיול חדש):</strong>{" "}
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

        {statusMessage && <div style={styles.statusBanner}>{statusMessage}</div>}

        <div style={styles.grid}>
          <div style={styles.tile}>
            <h3>תכנון טיול חדש</h3>
            <p>צרו מסלול טיול מותאם אישית</p>
            <button style={styles.button} disabled={busy} onClick={startTrip}>
              לתכנון טיול
            </button>
            <div style={{ marginTop: "10px" }}>
              <button
                type="button"
                style={styles.secondaryButton}
                onClick={openNewTripWithProfileDefaults}
              >
                התאמה מהירה / זמנית כאן
              </button>
            </div>
          </div>

          <div style={styles.tile}>
            <h3>המסלולים שלי</h3>
            <p>צפו במסלולים ששמרתם</p>
            <button
              style={styles.button}
              onClick={() => alert("התכונה 'המסלולים שלי' תהיה זמינה בקרוב")}
            >
              המסלולים שלי
            </button>
          </div>

          <div style={styles.tile}>
            <h3>העדפות אישיות</h3>
            <p>עדכנו את ההעדפות הקבועות בפרופיל</p>
            <Link to="/profile">לפרופיל שלי</Link>
            <Link to="/explore">מאגר מסלולים ציבוריים</Link>
          </div>
        </div>

        {/* טופס תכנון טיול חדש */}
        {showNewTripForm && (
          <form style={styles.card} onSubmit={handleCreateTrip}>
            <h3>תכנון טיול חדש (מאותחל מהפרופיל הקבוע)</h3>

            <label style={styles.label}>יעד</label>
            <input
              style={styles.input}
              placeholder="למשל: ירושלים / הצפון"
              value={newTripDraft.destination}
              onChange={(e) =>
                setNewTripDraft((prev) => ({ ...prev, destination: e.target.value }))
              }
            />

            <label style={styles.label}>משך הטיול (ימים)</label>
            <input
              type="number"
              min={1}
              max={30}
              style={styles.input}
              value={newTripDraft.days}
              onChange={(e) =>
                setNewTripDraft((prev) => ({ ...prev, days: e.target.value }))
              }
            />

            <div style={styles.twoCols}>
              <div>
                <label style={styles.label}>סוג/קצב טיול</label>
                <select
                  style={styles.input}
                  value={newTripDraft.pace}
                  onChange={(e) =>
                    setNewTripDraft((prev) => ({ ...prev, pace: e.target.value }))
                  }
                >
                  <option>רגוע</option>
                  <option>בינוני</option>
                  <option>אינטנסיבי</option>
                </select>
              </div>
              <div>
                <label style={styles.label}>אמצעי תחבורה</label>
                <input
                  style={styles.input}
                  value={newTripDraft.transport}
                  onChange={(e) =>
                    setNewTripDraft((prev) => ({ ...prev, transport: e.target.value }))
                  }
                />
              </div>
            </div>

            <label style={styles.label}>תחומי עניין (מופרדים בפסיק)</label>
            <input
              style={styles.input}
              value={newTripDraft.interestsText}
              onChange={(e) =>
                setNewTripDraft((prev) => ({ ...prev, interestsText: e.target.value }))
              }
            />

            {newTripError && <p style={styles.errorText}>{newTripError}</p>}

            <div style={styles.actionsRow}>
              <button type="submit" style={styles.button}>
                יצירת טיול פעיל
              </button>
              <button
                type="button"
                style={styles.secondaryButton}
                onClick={() => setShowNewTripForm(false)}
              >
                ביטול
              </button>
            </div>
          </form>
        )}

        {/* טיול פעיל + התאמה זמנית (US11 / US38) */}
        {activeTrip && (
          <section style={styles.card}>
            <div style={styles.tripHeaderRow}>
              <div>
                <h3 style={{ margin: 0 }}>
                  טיול פעיל: {activeTrip.destination} ({activeTrip.days} ימים)
                </h3>
                <p style={styles.tripMeta}>
                  קצב: {activeTrip.pace} | תחבורה: {activeTrip.transport} | תחומי עניין:{" "}
                  {activeTrip.interests.join(", ")}
                </p>
              </div>
              {activeTrip.isTempModified && (
                <span style={styles.tempBadge}>מותאם זמנית לטיול זה בלבד</span>
              )}
            </div>

            {routeConfirmed && (
              <div style={styles.mapPreviewBox}>
                <strong>תצוגת מסלול מעודכנת (להצגה במפה):</strong>
                <ul style={styles.stopsList}>
                  {activeTrip.stops.map((stop) => (
                    <li key={stop.order}>
                      <strong>{stop.order}. {stop.title}</strong> — {stop.note}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div style={styles.actionsRow}>
              <button style={styles.button} onClick={openTempEditModal}>
                התאם העדפות זמנית לטיול זה
              </button>
              <button
                style={styles.secondaryButton}
                onClick={openNewTripWithProfileDefaults}
              >
                תכנון טיול חדש (מהפרופיל)
              </button>
            </div>
          </section>
        )}

        {/* טופס התאמה זמנית לטיול הפעיל */}
        {showTempEdit && tempDraft && (
          <form style={styles.tempEditCard} onSubmit={handleConfirmTempUpdate}>
            <h3>התאמת העדפות זמנית לטיול הנוכחי</h3>
            <p style={styles.helperText}>
              השינויים יחולו על הטיול הפעיל ל-{activeTrip.destination} בלבד ולא ישנו את הפרופיל הקבוע.
            </p>

            <div style={styles.twoCols}>
              <div>
                <label style={styles.label}>משך הטיול (ימים)</label>
                <input
                  type="number"
                  min={1}
                  max={30}
                  style={styles.input}
                  value={tempDraft.days}
                  onChange={(e) =>
                    setTempDraft((prev) => ({ ...prev, days: e.target.value }))
                  }
                />
              </div>
              <div>
                <label style={styles.label}>סוג/קצב טיול</label>
                <select
                  style={styles.input}
                  value={tempDraft.pace}
                  onChange={(e) =>
                    setTempDraft((prev) => ({ ...prev, pace: e.target.value }))
                  }
                >
                  <option>רגוע</option>
                  <option>בינוני</option>
                  <option>אינטנסיבי</option>
                </select>
              </div>
            </div>

            <label style={styles.label}>אמצעי תחבורה</label>
            <input
              style={styles.input}
              value={tempDraft.transport}
              onChange={(e) =>
                setTempDraft((prev) => ({ ...prev, transport: e.target.value }))
              }
            />

            <label style={styles.label}>תחומי עניין (מופרדים בפסיק)</label>
            <input
              style={styles.input}
              value={tempDraft.interestsText}
              onChange={(e) =>
                setTempDraft((prev) => ({ ...prev, interestsText: e.target.value }))
              }
            />

            {tempError && <p style={styles.errorText}>{tempError}</p>}

            <div style={styles.actionsRow}>
              <button type="submit" style={styles.button}>
                אישור ועדכון המסלול
              </button>
              <button
                type="button"
                style={styles.secondaryButton}
                onClick={handleCancelTempEdit}
              >
                ביטול
              </button>
            </div>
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
    padding: "40px 24px 60px",
    textAlign: "center"
  },
  hero: {
    background: "linear-gradient(130deg,#a83b1c,#d3910e)",
    color: "white",
    padding: "32px",
    borderRadius: 20,
    textAlign: "right"
  },
  prefsBanner: {
    background: "white",
    maxWidth: "860px",
    margin: "20px auto 0",
    padding: "16px 24px",
    borderRadius: "10px",
    boxShadow: "0 2px 10px #0001",
    fontSize: "15px"
  },
  statusBanner: {
    background: "#eff6ff",
    color: "#1e40af",
    maxWidth: "860px",
    margin: "12px auto 0",
    padding: "12px 20px",
    borderRadius: "8px",
    border: "1px solid #bfdbfe",
    fontSize: "14px"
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
    maxWidth: "960px",
    margin: "28px auto 0"
  },
  tile: {
    background: "white",
    padding: "26px",
    borderRadius: "12px",
    boxShadow: "0 4px 15px #0001"
  },
  card: {
    background: "white",
    maxWidth: "700px",
    margin: "28px auto 0",
    padding: "26px",
    borderRadius: "12px",
    boxShadow: "0 4px 18px #0001",
    textAlign: "right"
  },
  tempEditCard: {
    background: "#fffbeb",
    border: "1px solid #fde68a",
    maxWidth: "700px",
    margin: "20px auto 0",
    padding: "26px",
    borderRadius: "12px",
    textAlign: "right"
  },
  tripHeaderRow: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "flex-start",
    gap: "12px",
    flexWrap: "wrap"
  },
  tripMeta: {
    margin: "6px 0 0",
    color: "#4b5563",
    fontSize: "14px"
  },
  tempBadge: {
    background: "#fef3c7",
    color: "#92400e",
    padding: "6px 12px",
    borderRadius: "999px",
    fontSize: "12px",
    fontWeight: "bold"
  },
  mapPreviewBox: {
    background: "#f8fafc",
    border: "1px solid #e2e8f0",
    borderRadius: "8px",
    padding: "14px 18px",
    margin: "16px 0"
  },
  stopsList: {
    margin: "8px 0 0",
    paddingRight: "20px"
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
  helperText: {
    fontSize: "13px",
    color: "#92400e",
    marginTop: "4px"
  },
  errorText: {
    color: "#dc2626",
    fontSize: "14px",
    margin: "6px 0"
  },
  input: {
    width: "100%",
    boxSizing: "border-box",
    padding: "10px 12px",
    marginBottom: "14px",
    border: "1px solid #ddd",
    borderRadius: "7px",
    background: "white"
  },
  actionsRow: {
    display: "flex",
    gap: "12px",
    flexWrap: "wrap",
    marginTop: "8px"
  },
  button: {
    background: "#ad4f15",
    color: "white",
    border: "none",
    padding: "11px 18px",
    borderRadius: "7px",
    cursor: "pointer"
  },
  secondaryButton: {
    background: "#e5e7eb",
    color: "#111827",
    border: "none",
    padding: "11px 18px",
    borderRadius: "7px",
    cursor: "pointer"
  },
  logout: {
    border: "none",
    background: "none",
    color: "#ad4f15",
    cursor: "pointer"
  }
};
