import React, { useEffect, useState } from "react";
import { api, clearSession, beginTrip } from "../auth";
import { Link, useNavigate } from "react-router-dom";

export default function Home() {
  const navigate = useNavigate();

  const [user, setUser] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { api("/me").then(setUser).catch(err => setError(err.message)); }, []);
  const logout = async () => {
    setBusy(true); setError("");
    try {
      await api("/logout", { method: "POST" });
      clearSession();
      navigate("/login", { replace: true });
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  };
  const startTrip = async () => {
    setBusy(true); setError(""); setMessage("");
    try { await beginTrip(); navigate("/plan"); }
    catch (err) { setError(err.message); }
    finally { setBusy(false); }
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
        <section style={styles.hero}><h1>משתמש יקר שלום, לאן נוסעים היום?</h1><p>שלום {user.fullName || user.email || "אורח"}</p><p>מתכנן הטיולים החכם שלכם מבוסס AI</p></section>
        {error && <p role="alert">{error}</p>}
        {message && <p role="status">{message}</p>}

        <div style={styles.grid}>
          <div style={styles.tile}>
            <h3>תכנון טיול חדש</h3>
            <p>צרו מסלול טיול מותאם אישית</p>
            <button style={styles.button} disabled={busy} onClick={startTrip}>
              לתכנון טיול
            </button>
          </div>

          <div style={styles.tile}>
            <h3>המסלולים שלי</h3>
            <p>צפו במסלולים ששמרתם</p>
            <button style={styles.button} onClick={() => alert("התכונה 'המסלולים שלי' תהיה זמינה בקרוב")}>
              המסלולים שלי
            </button>
          </div>

          <div style={styles.tile}>
            <h3>העדפות אישיות</h3>
            <p>עדכנו את העדפות הטיול שלכם</p>
            <Link to="/profile">לפרופיל שלי</Link>
          </div>
        </div>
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
  hero: { background: "linear-gradient(130deg,#a83b1c,#d3910e)", color: "white", padding: "32px", borderRadius: 20, textAlign: "right" },
  grid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
    gap: "20px",
    marginTop: "40px"
  },
  tile: {
    background: "white",
    padding: "30px",
    borderRadius: "12px",
    boxShadow: "0 4px 15px #0001"
  },
  button: {
    background: "#ad4f15",
    color: "white",
    border: "none",
    padding: "12px 20px",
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
