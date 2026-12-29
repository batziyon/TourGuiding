import React from "react";
import { Link, useNavigate } from "react-router-dom";

export default function Home() {
  const navigate = useNavigate();

  const user = JSON.parse(sessionStorage.getItem("user") || "{}");

  const logout = () => {
    sessionStorage.clear();
    navigate("/login");
  };

  return (
    <div style={styles.page}>
      <header style={styles.header}>
        <h2>TourGuiding</h2>
        <nav>
          <Link to="/plan">תכנון מסלול AI</Link>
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

        <div style={styles.grid}>
          <div style={styles.tile}>
            <h3>תכנון טיול חדש</h3>
            <p>צרו מסלול טיול מותאם אישית</p>
            <button style={styles.button} onClick={() => navigate("/plan")}>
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
    background: "#2563eb",
    color: "white",
    border: "none",
    padding: "12px 20px",
    borderRadius: "7px",
    cursor: "pointer"
  },
  logout: {
    border: "none",
    background: "none",
    color: "#2563eb",
    cursor: "pointer"
  }
};