import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, clearSession } from "../auth";
import "./account.css";

const interests = [
  ["היסטוריה", "היסטוריה"],
  ["ארכיאולוגיה", "ארכיאולוגיה"],
  ["אוכל", "קולינריה"],
  ["תרבות", "אמנות ותרבות"],
  ["טבע ונופים", "טבע ונופים"],
  ["נקודות תצפית", "נקודות תצפית"],
  ["קניות", "קניות ושופינג"],
  ["משפחות וילדים", "משפחות וילדים"],
  ["חיי לילה וברים", "חיי לילה וברים"],
  ["אטרקציות", "אטרקציות"]
];

const options = {
  pace: [
    ["רגוע", "רגוע ואיטי"],
    ["בינוני", "מאוזן"],
    ["אינטנסיבי", "אינטנסיבי ומהיר"]
  ],
  difficulty: [
    ["קל", "קל"],
    ["בינוני", "בינוני"],
    ["קשה", "מאתגר"]
  ],
  transport: [
    ["הליכה", "הליכה רגלית"],
    ["תחבורה ציבורית", "תחבורה ציבורית"],
    ["רכב", "רכב שכור"],
    ["אופניים", "אופניים וקורקינט"]
  ]
};

const DEFAULT_PREFERENCES = {
  tripType: "עצמאי",
  difficulty: "בינוני",
  pace: "בינוני",
  interests: [],
  transport: "רכב",
  budget: "בינוני",
  accessibility: "ללא דרישות מיוחדות",
  notes: ""
};

export default function Profile() {
  const navigate = useNavigate();
  const [user, setUser] = useState(null);
  const [preferences, setPreferences] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    Promise.all([api("/me"), api("/preferences")])
      .then(([u, p]) => {
        setUser(u);
        setPreferences({
          ...DEFAULT_PREFERENCES,
          ...(p || {}),
          interests: Array.isArray(p?.interests) ? p.interests : []
        });
      })
      .catch((e) => setError(e.message));
  }, []);

  const update = (field, value) => {
    setPreferences((prev) => ({ ...prev, [field]: value }));
    setMessage("");
    setError("");
  };

  const toggle = (value) => {
    const selected = preferences.interests.includes(value);
    if (!selected && preferences.interests.length >= 5) {
      setError("ניתן לבחור עד חמישה תחומי עניין");
      return;
    }
    update(
      "interests",
      selected
        ? preferences.interests.filter((i) => i !== value)
        : [...preferences.interests, value]
    );
  };

  const save = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const updated = await api("/preferences", {
        method: "PUT",
        body: JSON.stringify(preferences)
      });
      setPreferences({
        ...DEFAULT_PREFERENCES,
        ...(updated || {}),
        interests: Array.isArray(updated?.interests)
          ? updated.interests
          : preferences.interests
      });
      setMessage(
        user.demo
          ? "ההעדפות נשמרו להדגמה הנוכחית"
          : "השינויים בפרופיל נשמרו בהצלחה"
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const logout = async () => {
    setBusy(true);
    setError("");
    try {
      await api("/logout", { method: "POST" });
      clearSession();
      navigate("/login", { replace: true });
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const radios = (field, label) => (
    <fieldset className="tg-section">
      <legend>{label}</legend>
      {options[field].map(([value, name]) => (
        <label key={value} className="tg-choice">
          <span>{name}</span>
          <input
            type="radio"
            name={field}
            checked={preferences[field] === value}
            onChange={() => update(field, value)}
          />
        </label>
      ))}
    </fieldset>
  );

  return (
    <main className="tg-account" dir="rtl">
      <div className="tg-profile">
        <header className="tg-brand">
          <span className="tg-brand-icon" aria-hidden="true">⌖</span> TourGuiding
        </header>
        {error && <p role="alert" className="tg-error">{error}</p>}
        {!preferences && !error && <p role="status">טוען פרופיל...</p>}
        {user && preferences && (
          <>
            <section className="tg-card tg-split">
              <div className="tg-identity">
                <div className="tg-avatar" aria-hidden="true">
                  {(user.fullName || "א").trim().slice(0, 2)}
                </div>
                <div>
                  <p className="tg-muted">פרופיל משתמש והעדפות קבועות</p>
                  <h1>{user.fullName}</h1>
                  {user.email && <p dir="ltr">{user.email}</p>}
                  {user.createdAt && (
                    <p className="tg-muted">
                      חבר ב־TourGuiding מאז{" "}
                      {new Date(user.createdAt).toLocaleDateString("he-IL", {
                        year: "numeric",
                        month: "long"
                      })}
                    </p>
                  )}
                </div>
              </div>
              <button
                className="tg-choice"
                type="button"
                onClick={logout}
                disabled={busy}
              >
                התנתק ↗
              </button>
            </section>
            {!user.demo && (
              <Link to="/personal-details">עריכת פרטים אישיים</Link>
            )}
            <aside className="tg-info">
              <strong>הפרדה מוחלטת בין העדפות קבועות לשינויים בטיול בודד</strong>
              <div>
                העדפות הפרופיל משמשות ברירת מחדל לתכנון טיולים חדשים. שינוי
                הגדרות בטיול פעיל נשמר עבור הטיול הנוכחי בלבד, ואינו משנה את
                הפרופיל הקבוע.
              </div>
            </aside>
            <form className="tg-card" onSubmit={save}>
              <div className="tg-split">
                <h2>העדפות הפרופיל הקבועות שלך</h2>
                <button className="tg-primary" type="submit" disabled={busy}>
                  {busy ? "שומר..." : "שמור שינויים בפרופיל"}
                </button>
              </div>
              <fieldset disabled={busy} className="tg-section">
                <legend>תחומי עניין קבועים (עד 5)</legend>
                <div className="tg-grid3 tg-interests">
                  {interests.map(([value, label]) => (
                    <button
                      key={value}
                      type="button"
                      aria-pressed={preferences.interests.includes(value)}
                      className={
                        "tg-choice" +
                        (preferences.interests.includes(value) ? " selected" : "")
                      }
                      onClick={() => toggle(value)}
                    >
                      {label}
                      {preferences.interests.includes(value) && (
                        <span aria-hidden="true">✓</span>
                      )}
                    </button>
                  ))}
                </div>
                <div className="tg-grid2">
                  {radios("pace", "קצב טיול קבוע")}
                  {radios("difficulty", "רמת כושר וקושי מועדפת")}
                </div>
                <fieldset className="tg-section">
                  <legend>אמצעי תחבורה ראשי מועדף</legend>
                  <div className="tg-grid3">
                    {options.transport.map(([value, label]) => (
                      <button
                        type="button"
                        key={value}
                        aria-pressed={preferences.transport === value}
                        className={
                          "tg-choice transport" +
                          (preferences.transport === value ? " selected" : "")
                        }
                        onClick={() => update("transport", value)}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                </fieldset>
                <div className="tg-grid3">
                  {Object.entries({
                    tripType: ["סוג טיול", "עצמאי", "זוגי", "משפחתי", "קבוצתי"],
                    budget: ["תקציב", "נמוך", "בינוני", "גבוה"],
                    accessibility: [
                      "נגישות",
                      "ללא דרישות מיוחדות",
                      "נגישות לכיסאות גלגלים",
                      "מסלולים קלים"
                    ]
                  }).map(([field, [label, ...values]]) => (
                    <label key={field}>
                      {label}
                      <select
                        className="tg-input"
                        value={preferences[field]}
                        onChange={(e) => update(field, e.target.value)}
                      >
                        {values.map((v) => (
                          <option key={v}>{v}</option>
                        ))}
                      </select>
                    </label>
                  ))}
                </div>
                <label htmlFor="notes">הערות אישיות למדריך ה־AI</label>
                <textarea
                  id="notes"
                  className="tg-input"
                  rows={3}
                  maxLength={1000}
                  value={preferences.notes || ""}
                  onChange={(e) => update("notes", e.target.value)}
                  placeholder="למשל: אני אוהב סיפורים היסטוריים ובתי קפה מקומיים."
                />
              </fieldset>
              {message && (
                <p className="tg-status" role="status">
                  {message}
                </p>
              )}
              <button type="submit" className="tg-primary" disabled={busy}>
                {busy ? "שומר..." : "שמור שינויים בפרופיל"}
              </button>
            </form>
            <section className="tg-card">
              <h2>המסלולים השמורים שלך</h2>
              <p className="tg-muted">
                תצוגת המסלולים השמורים תופיע לאחר חיבור מודול המסלולים של
                הצוות.
              </p>
            </section>
            <nav className="tg-profile-nav" aria-label="ניווט">
              <Link to="/home">בית</Link>
              <span aria-current="page">פרופיל</span>
            </nav>
          </>
        )}
      </div>
    </main>
  );
}
