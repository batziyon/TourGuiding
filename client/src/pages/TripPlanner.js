import React, { useEffect, useState, useRef } from "react";
import { Link } from "react-router-dom";
import { api, clearSession, getUser } from "../auth";
import TripReviews from "../components/TripReviews";
import TripRouteEditor, { SavedTripList, RouteOverview } from "../components/TripRouteEditor";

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
  const [mapDay, setMapDay] = useState("all");
  const [routeEpoch, setRouteEpoch] = useState(0);
  const [routeDirty, setRouteDirty] = useState(false);
  const [routeSaving, setRouteSaving] = useState(false);
  const [savedRefresh, setSavedRefresh] = useState(0);
  const routeSaveRef = useRef(false);

  // Task 4: state למניעת race condition - מונע שמירה אוטומטית לפני סיום שחזור
  const [isDraftRestored, setIsDraftRestored] = useState(false);

  // Task 6: מניעת בקשות כפולות - נעילה מיידית
  const activeRequestRef = useRef(null);

  // Task 4: פונקציות עזר לניהול טיוטות
  const getUserId = () => {
    try {
      const user = getUser();
      return user?.userId ?? user?.user_id ?? user?.id ?? null;
    } catch {
      return null;
    }
  };

  const getDraftKey = (userId) => `tripPlannerDraft_user_${userId}`;
  const getLastPlanKey = (userId) => `lastPlanResult_user_${userId}`;

  const saveDraft = () => {
    try {
      const userId = getUserId();
      if (!userId) return; // לא שומרים אם אין משתמש מחובר

      const draft = {
        destination,
        durationValue,
        durationUnit,
        startTime,
        useProfilePrefs,
        tempPrefs: useProfilePrefs ? null : tempPrefs,
        timestamp: Date.now(),
        userId, // validation - ודא שהטיוטה שייכת למשתמש הנכון
      };

      const key = getDraftKey(userId);
      localStorage.setItem(key, JSON.stringify(draft));
    } catch (error) {
      // סילנט פול - אם localStorage נכשל, הטופס ממשיך לעבוד
      console.warn("Failed to save draft:", error);
    }
  };

  const loadDraft = () => {
    try {
      const userId = getUserId();
      if (!userId) return null; // אין משתמש → אין טיוטה

      const key = getDraftKey(userId);
      const stored = localStorage.getItem(key);
      if (!stored) return null;

      const draft = JSON.parse(stored);

      // Validation 1 - בדיקה שהטיוטה שייכת למשתמש הנוכחי
      if (draft.userId !== userId) {
        console.warn("Draft belongs to different user, ignoring");
        localStorage.removeItem(key);
        return null;
      }

      // Validation 2 - בדיקת גיל הטיוטה (7 ימים)
      const DRAFT_MAX_AGE_MS = 7 * 24 * 60 * 60 * 1000;
      if (Date.now() - draft.timestamp > DRAFT_MAX_AGE_MS) {
        console.log("Draft expired, removing");
        localStorage.removeItem(key);
        return null;
      }

      // Validation 3 - בדיקת שלמות הנתונים
      if (
        typeof draft.destination !== "string" ||
        typeof draft.durationValue !== "number" ||
        !draft.durationUnit ||
        !draft.startTime
      ) {
        console.warn("Draft data corrupted, ignoring");
        localStorage.removeItem(key);
        return null;
      }

      return draft;
    } catch (error) {
      // טיוטה פגומה (JSON לא תקין) → לא קורס את העמוד
      console.warn("Failed to load draft:", error);
      return null;
    }
  };

  const clearDraft = () => {
    try {
      const userId = getUserId();
      if (!userId) return;

      const key = getDraftKey(userId);
      localStorage.removeItem(key);
    } catch (error) {
      console.warn("Failed to clear draft:", error);
    }
  };

  const persistLastPlan = (data) => {
    try {
      const userId = getUserId();
      if (!userId || !data) return;
      sessionStorage.setItem(getLastPlanKey(userId), JSON.stringify(data));
    } catch (error) {
      console.warn("Failed to persist last plan:", error);
    }
  };

  const restoreLastPlan = () => {
    try {
      const userId = getUserId();
      if (!userId) return null;
      const stored = sessionStorage.getItem(getLastPlanKey(userId));
      if (!stored) return null;
      return JSON.parse(stored);
    } catch (error) {
      console.warn("Failed to restore last plan:", error);
      return null;
    }
  };

  const getToken = () => getUser()?.token || "";

  useEffect(() => {
    // Task 4: שחזור טיוטה מ-localStorage (לפני טעינת העדפות מהשרת)
    const draft = loadDraft();
    if (draft) {
      setDestination(draft.destination || "");
      setDurationValue(draft.durationValue || 1);
      setDurationUnit(draft.durationUnit || "days");
      setStartTime(draft.startTime || "09:00");
      setUseProfilePrefs(draft.useProfilePrefs ?? true);

      // שחזור tempPrefs רק אם המשתמש בחר "עריכה זמנית"
      if (draft.tempPrefs && draft.useProfilePrefs === false) {
        setTempPrefs(draft.tempPrefs);
      }
    }

    // שחזור המסלול האחרון כדי ש-trip_id והביקורות יישארו אחרי רענון (F5)
    const savedPlan = restoreLastPlan();
    if (savedPlan && Array.isArray(savedPlan.stops)) {
      setPlanResult(savedPlan);
      setRouteDirty(Boolean(savedPlan.route_dirty));
      setSelectedStopOrder(savedPlan.stops?.[0]?.order || null);
    }

    // טעינת העדפות מהפרופיל - שימוש ב-api() helper מ-auth.js
    const fetchPreferences = async () => {
      const token = getToken();
      if (!token) {
        clearSession();
        window.location.replace("/login");
        return;
      }
      try {
        const data = await api("/preferences");

        // נרמול trip_type/tripType
        const normalized = {
          ...data,
          trip_type: data.tripType || data.trip_type || "עצמאי",
        };

        // עדכון profilePrefs מהשרת (תמיד)
        setProfilePrefs(normalized);

        // עדכון tempPrefs רק אם אין טיוטה או אם המשתמש בחר "שימוש בפרופיל"
        if (!draft || draft.useProfilePrefs) {
          setTempPrefs(normalized);
        }

        setPreferencesReady(true);
      } catch (err) {
        setError(err.message || "שגיאה בטעינת העדפות");
      } finally {
        // Task 4: מסמן שהשחזור הסתיים - מאפשר שמירה אוטומטית
        setIsDraftRestored(true);
      }
    };
    fetchPreferences();
  }, []);

  // Task 4: שמירה אוטומטית בכל שינוי בשדות הטופס או ההעדפות
  // רק אחרי שהשחזור הסתיים (מניעת race condition)
  useEffect(() => {
    if (isDraftRestored) {
      saveDraft();
    }
  }, [
    destination,
    durationValue,
    durationUnit,
    startTime,
    useProfilePrefs,
    tempPrefs,
    isDraftRestored,
  ]);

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

    // Task 6: בדיקת נעילה - אם כבר קיימת בקשה פעילה, אל תשלח נוספת
    if (activeRequestRef.current || routeSaveRef.current) {
      console.warn("Request already in progress, ignoring duplicate");
      return;
    }

    if (!preferencesReady) {
      setError("יש לטעון את העדפות המשתמש לפני תכנון הטיול.");
      return;
    }

    if (routeDirty && !window.confirm("יש שינויים שלא נשמרו. ליצור מסלול חדש בכל זאת?")) return;
    setError("");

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

    // Task 6: הפעלת נעילה
    activeRequestRef.current = true;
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

      if (res.status === 429) {
        throw new Error("קיבלת יותר מדי בקשות. אנא המתיני 30 שניות ונסי שוב.");
      }

      if (res.status >= 500) {
        throw new Error("השרת נתקל בבעיה זמנית. אנא נסי שוב בעוד מספר רגעים.");
      }

      if (!res.ok) {
        throw new Error(data.detail || "אירעה שגיאה ביצירת המסלול. אנא נסי שוב.");
      }

      // Task 3: עדכון planResult רק בהצלחה (AI או Fallback)
      const result = {
        ...data,
        start_time: data.start_time || startTime,
        preferences: data.preferences || (useProfilePrefs ? profilePrefs : tempPrefs),
        route_dirty: false,
      };
      setPlanResult(result);
      setRouteEpoch(value => value + 1);
      setRouteDirty(false);
      setMapDay("all");
      setSelectedStopOrder(result.stops?.[0]?.order || null);
      persistLastPlan(result);

      // Task 4: מחיקת טיוטה רק אחרי קבלת מסלול תקין (AI או Fallback)
      clearDraft();
    } catch (err) {
      if (err.message === "Failed to fetch") {
        setError(
          "לא ניתן להתחבר לשירות כרגע. אנא בדקי את החיבור לאינטרנט ונסי שוב."
        );
      } else {
        setError(
          err.message ||
            "אירעה שגיאה בעת יצירת המסלול. אנא נסי שוב או בחרי יעד אחר."
        );
      }
      throw err;
    } finally {
      setIsLoading(false);
      activeRequestRef.current = null;
    }
  };

  // Task 6: פונקציה לניסיון חוזר אוטומטי על שגיאות תקשורת זמניות
  const handlePlanTripWithRetry = async (e, retryCount = 0) => {
    const MAX_RETRIES = 1;

    try {
      await handlePlanTrip(e);
    } catch (err) {
      const isNetworkError =
        err.message ===
        "לא ניתן להתחבר לשירות כרגע. אנא בדקי את החיבור לאינטרנט ונסי שוב.";
      const isServerError = err.message.includes("השרת נתקל בבעיה זמנית");
      const shouldRetry =
        (isNetworkError || isServerError) && retryCount < MAX_RETRIES;

      if (shouldRetry) {
        setError(`מנסה שוב... (ניסיון ${retryCount + 2} מתוך 2)`);
        await new Promise((resolve) => setTimeout(resolve, 1500));
        return handlePlanTripWithRetry(null, retryCount + 1);
      }
    }
  };

  const setEditorBusy = (value) => {
    routeSaveRef.current = value;
    setRouteSaving(value);
  };
  const applyRouteEdit = (next, order) => {
    const draft = {...next, route_dirty: true};
    setPlanResult(draft);
    setRouteDirty(true);
    setSelectedStopOrder(order ?? draft.stops[0]?.order ?? null);
    persistLastPlan(draft);
  };
  const acceptSavedRoute = (next, order) => {
    const saved = {...next, route_dirty: false};
    setPlanResult(saved);
    setRouteDirty(false);
    setSelectedStopOrder(order ?? saved.stops[0]?.order ?? null);
    persistLastPlan(saved);
    setSavedRefresh(n => n + 1);
  };
  const openSavedRoute = (trip) => {
    if (routeSaving || isLoading) return;
    if (routeDirty && !window.confirm("יש שינויים שלא נשמרו. לעבור למסלול שמור בכל זאת?")) return;
    setPlanResult({...trip, route_dirty: false});
    setRouteEpoch(value => value + 1);
    setRouteDirty(false);
    setMapDay("all");
    setSelectedStopOrder(trip.stops?.[0]?.order ?? null);
    setDestination(trip.destination);
    setDurationValue(trip.duration_value);
    setDurationUnit(trip.duration_unit);
    setStartTime(trip.start_time || "09:00");
    if (trip.preferences && Object.keys(trip.preferences).length) {
      setUseProfilePrefs(false);
      setTempPrefs({...profilePrefs, ...trip.preferences});
    }
    persistLastPlan({...trip, route_dirty: false});
  };
  const mappedStops = (planResult?.stops || []).filter(s => mapDay === "all" || String(s.day) === mapDay);
  const selectedStop = mappedStops.find(s => s.order === selectedStopOrder) || mappedStops[0];

  const currentTripId =
    planResult?.trip_id ?? planResult?.tripId ?? planResult?.id ?? null;

  return (
    <div style={styles.page}>
      <div style={styles.container}>
        <div style={styles.header}>
          <h1>תכנון מסלול טיול עם AI</h1>
          <Link to="/home" style={styles.backLink}>
            חזרה למסך הבית
          </Link>
        </div>

        <SavedTripList onOpen={openSavedRoute} refreshKey={savedRefresh} disabled={isLoading || routeSaving}
          initialOpen={new URLSearchParams(window.location.search).get("saved")==="1"}/>
        <form style={styles.card} onSubmit={handlePlanTripWithRetry}>
          <div style={styles.row}>
            <div style={styles.col}>
              <label>יעד הטיול *</label>
              <input
                type="text"
                style={styles.input}
                placeholder="לדוגמה: ירושלים, רומא, פריז..."
                value={destination}
                onChange={(e) => setDestination(e.target.value)}
                disabled={isLoading || routeSaving}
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
                onChange={(e) => setDurationValue(Number(e.target.value) || 1)}
                disabled={isLoading || routeSaving}
              />
            </div>

            <div style={{ ...styles.col, maxWidth: "160px" }}>
              <label>יחידה</label>
              <select
                style={styles.input}
                value={durationUnit}
                onChange={(e) => setDurationUnit(e.target.value)}
                disabled={isLoading || routeSaving}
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
                disabled={isLoading || routeSaving}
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
                onClick={() => handlePlanTripWithRetry(null)}
                disabled={isLoading || routeSaving}
              >
                ניסיון חוזר
              </button>
            </div>
          )}

          <button style={styles.button} disabled={isLoading || routeSaving || !preferencesReady}>
            {isLoading ? "בונה עבורך מסלול חכם..." : "צור מסלול טיול"}
          </button>
        </form>

        {planResult && (
          <div style={styles.resultsGrid} className="trip-results-grid">
            {planResult.is_fallback && (
              <div style={styles.fallbackWarningBox}>
                <strong>⚠️ שירות ה-AI אינו זמין כרגע</strong>
                <p style={{ margin: "4px 0 0 0", fontSize: "13px" }}>
                  המסלול נוצר מתוך מאגר מידע מקומי מאומת. ניתן לנסות שוב
                  מאוחר יותר לקבלת המלצות מותאמות אישית באמצעות AI.
                </p>
              </div>
            )}

            {planResult.generation_time_seconds && (
              <div style={styles.aiInfoBox}>
                ⚡ המסלול נוצר תוך {planResult.generation_time_seconds} שניות
              </div>
            )}

            <div style={styles.card}>
              <h2>
                לוח זמנים – {planResult.destination} ({planResult.transport})
              </h2>

              {planResult.availability_warning && (
                <div style={styles.warningBox}>
                  {planResult.availability_warning}
                </div>
              )}

              <TripRouteEditor
                key={routeEpoch}
                plan={{
                  ...planResult,
                  start_time: planResult.start_time || "09:00",
                  preferences: planResult.preferences || {...profilePrefs, transport: planResult.transport}
                }}
                selectedOrder={selectedStopOrder}
                onSelect={setSelectedStopOrder}
                onFilterDay={setMapDay}
                onChange={applyRouteEdit}
                onSaved={acceptSavedRoute}
                busy={isLoading || routeSaving}
                setBusy={setEditorBusy}
                dirty={routeDirty}
              />
            </div>

            <div style={styles.card}>
              <h2>מפת המסלול</h2>
              <RouteOverview stops={mappedStops} selectedOrder={selectedStopOrder} onSelect={setSelectedStopOrder}/>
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

            {currentTripId && (
                <div style={{ ...styles.card, gridColumn: "1 / -1" }}>
                  <TripReviews
                    tripId={currentTripId}
                    destination={planResult.destination}
                  />
                </div>
              )}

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
  aiInfoBox: {
    gridColumn: "1 / -1",
    background: "#f0fdf4",
    border: "1px solid #bbf7d0",
    color: "#15803d",
    padding: "12px 16px",
    borderRadius: "8px",
    textAlign: "center",
    fontSize: "14px",
    fontWeight: "500",
    marginBottom: "8px",
  },
  fallbackWarningBox: {
    gridColumn: "1 / -1",
    background: "#fff3cd",
    border: "1px solid #ffc107",
    color: "#856404",
    padding: "12px 16px",
    borderRadius: "8px",
    textAlign: "center",
    fontSize: "14px",
    fontWeight: "500",
    marginBottom: "8px",
  },
};
