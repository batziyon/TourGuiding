import React, { useEffect, useState, useCallback } from "react";
import { Link } from "react-router-dom";

const API_BASE_URL = process.env.REACT_APP_API_URL || "http://localhost:8000";
const EMAIL_REGEX = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const PHONE_REGEX = /^[0-9+\-\s()]{7,20}$/;

const DEFAULT_PREFERENCES = {
  pace: "בינוני",
  interests: [],
  transport: "רכב",
  budget: "בינוני",
  accessibility: "ללא דרישות מיוחדות"
};

export default function Profile() {
  // פרטי הפרופיל (US 13)
  const [originalProfile, setOriginalProfile] = useState({
    full_name: "",
    email: "",
    city: "",
    phone: ""
  });
  const [formData, setFormData] = useState({
    full_name: "",
    email: "",
    city: "",
    phone: ""
  });

  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [validationError, setValidationError] = useState("");
  const [saveError, setSaveError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");

  // העדפות טיול מול השרת (US 38 / preferences API)
  const [preferences, setPreferences] = useState(() => ({
    ...DEFAULT_PREFERENCES,
    ...JSON.parse(sessionStorage.getItem("preferences") || "{}")
  }));
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");

  const getToken = () =>
    sessionStorage.getItem("token") || localStorage.getItem("token") || "";

  const loadProfile = useCallback(async () => {
    setIsLoading(true);
    setLoadError("");
    setSuccessMessage("");
    setSaveError("");

    const token = getToken();
    if (!token) {
      setIsLoading(false);
      setLoadError("לא נמצא חיבור פעיל. אנא התחברי מחדש כדי לצפות בפרופיל.");
      return;
    }

    try {
      const response = await fetch(`${API_BASE_URL}/api/profile`, {
        method: "GET",
        headers: {
          Authorization: `Bearer ${token}`
        }
      });

      if (!response.ok) {
        const errData = await response.json().catch(() => ({}));
        throw new Error(errData.detail || "לא ניתן לטעון את פרטי הפרופיל.");
      }

      const data = await response.json();
      const loaded = {
        full_name: data.full_name || "",
        email: data.email || "",
        city: data.city || "",
        phone: data.phone || ""
      };

      setOriginalProfile(loaded);
      setFormData(loaded);

      // סנכרון user ב-sessionStorage
      const currentUser = JSON.parse(sessionStorage.getItem("user") || "{}");
      sessionStorage.setItem(
        "user",
        JSON.stringify({
          ...currentUser,
          fullName: loaded.full_name,
          email: loaded.email
        })
      );
    } catch (err) {
      setLoadError(err.message || "אירעה שגיאה בטעינת פרטי הפרופיל.");
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadProfile();
  }, [loadProfile]);

  useEffect(() => {
    let active = true;

    async function loadPreferences() {
      try {
        const res = await fetch(`${API_BASE_URL}/api/users/me/preferences`);
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        const data = await res.json();
        if (!active) return;

        const merged = {
          ...DEFAULT_PREFERENCES,
          pace: data.pace ?? DEFAULT_PREFERENCES.pace,
          interests: Array.isArray(data.interests)
            ? data.interests
            : DEFAULT_PREFERENCES.interests,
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

  const handleFieldChange = (field, value) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
    setValidationError("");
    setSaveError("");
    setSuccessMessage("");
  };

  const validateForm = () => {
    const fullName = formData.full_name.trim();
    const email = formData.email.trim();
    const city = formData.city.trim();
    const phone = formData.phone.trim();

    if (fullName.length < 2) {
      return "השם המלא חייב להכיל לפחות 2 תווים.";
    }
    if (!EMAIL_REGEX.test(email)) {
      return 'כתובת הדוא"ל אינה תקינה.';
    }
    if (city && city.length < 2) {
      return "שם העיר חייב להכיל לפחות 2 תווים.";
    }
    if (phone && !PHONE_REGEX.test(phone)) {
      return "מספר הטלפון אינו תקין (יש להזין 7-20 תווים מותרים בלבד).";
    }
    return "";
  };

  const saveProfile = async () => {
    if (isSaving) return;

    setValidationError("");
    setSaveError("");
    setSuccessMessage("");

    const errorMsg = validateForm();
    if (errorMsg) {
      setValidationError(errorMsg);
      return;
    }

    const token = getToken();
    if (!token) {
      setSaveError("פג תוקף ההתחברות. יש להתחבר מחדש.");
      return;
    }

    setIsSaving(true);
    try {
      const response = await fetch(`${API_BASE_URL}/api/profile`, {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({
          full_name: formData.full_name.trim(),
          email: formData.email.trim(),
          city: formData.city.trim(),
          phone: formData.phone.trim()
        })
      });

      if (!response.ok) {
        const errData = await response.json().catch(() => ({}));
        throw new Error(errData.detail || "שמירת הפרטים נכשלה.");
      }

      const updated = await response.json();
      const saved = {
        full_name: updated.full_name || "",
        email: updated.email || "",
        city: updated.city || "",
        phone: updated.phone || ""
      };

      setOriginalProfile(saved);
      setFormData(saved);

      const currentUser = JSON.parse(sessionStorage.getItem("user") || "{}");
      sessionStorage.setItem(
        "user",
        JSON.stringify({
          ...currentUser,
          fullName: saved.full_name,
          email: saved.email
        })
      );

      setSuccessMessage("פרטי הפרופיל נשמרו בהצלחה!");
    } catch (err) {
      // הטיוטה ב-formData נשמרת כדי שהמשתמש יוכל לתקן
      setSaveError(err.message || "אירעה שגיאה בשמירת הפרופיל.");
    } finally {
      setIsSaving(false);
    }
  };

  const cancelProfileChanges = () => {
    setFormData(originalProfile);
    setValidationError("");
    setSaveError("");
    setSuccessMessage("");
  };

  const hasProfileChanges =
    formData.full_name !== originalProfile.full_name ||
    formData.email !== originalProfile.email ||
    formData.city !== originalProfile.city ||
    formData.phone !== originalProfile.phone;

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
      const res = await fetch(`${API_BASE_URL}/api/users/me/preferences`, {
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

        {isLoading ? (
          <p style={{ textAlign: "center" }}>טוען פרטי פרופיל...</p>
        ) : loadError ? (
          <div>
            <div style={{ ...styles.alert, ...styles.error }}>{loadError}</div>
            <button style={styles.button} onClick={loadProfile}>
              נסה לטעון שוב
            </button>
          </div>
        ) : (
          <div>
            {validationError && (
              <div style={{ ...styles.alert, ...styles.error }}>
                {validationError}
              </div>
            )}
            {saveError && (
              <div style={{ ...styles.alert, ...styles.error }}>
                {saveError}
              </div>
            )}
            {successMessage && (
              <div style={{ ...styles.alert, ...styles.success }}>
                {successMessage}
              </div>
            )}

            <label>שם מלא</label>
            <input
              type="text"
              style={styles.input}
              value={formData.full_name}
              onChange={(e) => handleFieldChange("full_name", e.target.value)}
              disabled={isSaving}
            />

            <label>אימייל</label>
            <input
              type="email"
              style={{ ...styles.input, textAlign: "left" }}
              dir="ltr"
              value={formData.email}
              onChange={(e) => handleFieldChange("email", e.target.value)}
              disabled={isSaving}
            />

            <label>עיר מגורים</label>
            <input
              type="text"
              style={styles.input}
              value={formData.city}
              onChange={(e) => handleFieldChange("city", e.target.value)}
              placeholder="לדוגמה: ירושלים"
              disabled={isSaving}
            />

            <label>מספר טלפון</label>
            <input
              type="tel"
              style={{ ...styles.input, textAlign: "left" }}
              dir="ltr"
              value={formData.phone}
              onChange={(e) => handleFieldChange("phone", e.target.value)}
              placeholder="לדוגמה: 050-1234567"
              disabled={isSaving}
            />

            <div style={styles.buttonRow}>
              <button
                style={{
                  ...styles.button,
                  opacity: isSaving || !hasProfileChanges ? 0.6 : 1
                }}
                onClick={saveProfile}
                disabled={isSaving || !hasProfileChanges}
              >
                {isSaving ? "שומר..." : "שמירת פרטים"}
              </button>

              <button
                style={{
                  ...styles.cancelButton,
                  opacity: isSaving || !hasProfileChanges ? 0.6 : 1
                }}
                onClick={cancelProfileChanges}
                disabled={isSaving || !hasProfileChanges}
              >
                ביטול
              </button>
            </div>
          </div>
        )}

        <hr style={styles.divider} />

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
              {saving ? "שומר..." : "שמירת העדפות"}
            </button>
          </>
        )}

        {statusMsg && <p style={styles.status}>{statusMsg}</p>}

        <p style={{ marginTop: "20px", textAlign: "center" }}>
          <Link to="/home">חזרה למסך הבית</Link>
        </p>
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
    fontFamily: "Arial",
    padding: "20px"
  },
  card: {
    background: "white",
    width: "420px",
    maxWidth: "95%",
    padding: "35px",
    borderRadius: "15px",
    boxShadow: "0 4px 20px #0001"
  },
  input: {
    width: "100%",
    boxSizing: "border-box",
    padding: "12px",
    margin: "8px 0 16px",
    border: "1px solid #ddd",
    borderRadius: "7px",
    textAlign: "right"
  },
  buttonRow: {
    display: "flex",
    gap: "10px",
    marginTop: "6px"
  },
  button: {
    flex: 1,
    width: "100%",
    padding: "13px",
    background: "#2563eb",
    color: "white",
    border: "none",
    borderRadius: "7px",
    cursor: "pointer",
    fontWeight: "bold"
  },
  cancelButton: {
    flex: 1,
    padding: "13px",
    background: "#e5e7eb",
    color: "#374151",
    border: "none",
    borderRadius: "7px",
    cursor: "pointer",
    fontWeight: "bold"
  },
  alert: {
    padding: "10px 12px",
    borderRadius: "7px",
    marginBottom: "14px",
    fontSize: "14px"
  },
  error: {
    background: "#fef2f2",
    color: "#b91c1c",
    border: "1px solid #fecaca"
  },
  success: {
    background: "#f0fdf4",
    color: "#15803d",
    border: "1px solid #bbf7d0"
  },
  divider: {
    margin: "28px 0 20px",
    border: "none",
    borderTop: "1px solid #eee"
  },
  status: {
    marginTop: "12px",
    fontSize: "14px"
  }
};
