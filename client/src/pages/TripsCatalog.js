import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../auth";
import TripReviews from "../components/TripReviews";

const TRIP_TYPES = ["עצמאי", "משפחתי", "זוגי", "קבוצתי"];
const DIFFICULTIES = ["קל", "בינוני", "מאתגר"];

export default function TripsCatalog() {
  const [q, setQ] = useState("");
  const [destination, setDestination] = useState("");
  const [tripType, setTripType] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [durationUnit, setDurationUnit] = useState("");
  const [maxDuration, setMaxDuration] = useState("");
  const [minRating, setMinRating] = useState("");
  const [sort, setSort] = useState("newest");

  const [trips, setTrips] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const [selectedTrip, setSelectedTrip] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const fetchCatalog = useCallback(
    async (overrides = {}) => {
      setLoading(true);
      setError("");

      const params = new URLSearchParams();
      const state = {
        q,
        destination,
        tripType,
        difficulty,
        durationUnit,
        maxDuration,
        minRating,
        sort,
        ...overrides,
      };

      if (state.q.trim()) params.set("q", state.q.trim());
      if (state.destination.trim()) params.set("destination", state.destination.trim());
      if (state.tripType) params.set("trip_type", state.tripType);
      if (state.difficulty) params.set("difficulty", state.difficulty);
      if (state.durationUnit) params.set("duration_unit", state.durationUnit);
      if (state.maxDuration) params.set("max_duration", state.maxDuration);
      if (state.minRating) params.set("min_rating", state.minRating);
      if (state.sort) params.set("sort", state.sort);

      try {
        const data = await api(`/trips/public?${params.toString()}`, {
          authenticated: false,
        });
        setTrips(data.trips || []);
        setTotal(data.total || 0);
      } catch (err) {
        setError(err.message || "שגיאה בטעינת המסלולים הציבוריים.");
      } finally {
        setLoading(false);
      }
    },
    [q, destination, tripType, difficulty, durationUnit, maxDuration, minRating, sort]
  );

  useEffect(() => {
    fetchCatalog();
  }, [fetchCatalog]);

  const handleReset = () => {
    setQ("");
    setDestination("");
    setTripType("");
    setDifficulty("");
    setDurationUnit("");
    setMaxDuration("");
    setMinRating("");
    setSort("newest");
    setSelectedTrip(null);
    fetchCatalog({
      q: "",
      destination: "",
      tripType: "",
      difficulty: "",
      durationUnit: "",
      maxDuration: "",
      minRating: "",
      sort: "newest",
    });
  };

  const handleSelectTrip = async (tripId) => {
    setDetailLoading(true);
    setError("");
    try {
      const data = await api(`/trips/${tripId}`, { authenticated: false });
      setSelectedTrip(data);
    } catch (err) {
      setError(err.message || "שגיאה בטעינת פרטי המסלול.");
    } finally {
      setDetailLoading(false);
    }
  };

  const formatDuration = (value, unit) =>
    unit === "hours" ? `${value} שעות` : `${value} ימים`;

  return (
    <div style={styles.page}>
      <div style={styles.container}>
        <div style={styles.header}>
          <h1>מאגר מסלולים ציבוריים</h1>
          <div style={{ display: "flex", gap: 14 }}>
            <Link to="/plan" style={styles.link}>
              תכנון מסלול חדש
            </Link>
            <Link to="/home" style={styles.link}>
              חזרה לדף הבית
            </Link>
          </div>
        </div>

        <form
          style={styles.card}
          onSubmit={(e) => {
            e.preventDefault();
            fetchCatalog();
          }}
        >
          <div style={styles.row}>
            <div style={styles.col}>
              <label>חיפוש חופשי (שם מסלול, יעד או אטרקציה)</label>
              <input
                type="text"
                style={styles.input}
                placeholder="לדוגמה: ירושלים, כותל, מוזיאון..."
                value={q}
                onChange={(e) => setQ(e.target.value)}
              />
            </div>

            <div style={styles.col}>
              <label>עיר / יעד</label>
              <input
                type="text"
                style={styles.input}
                placeholder="לדוגמה: תל אביב, חיפה..."
                value={destination}
                onChange={(e) => setDestination(e.target.value)}
              />
            </div>

            <div style={styles.colSmall}>
              <label>סוג טיול</label>
              <select
                style={styles.input}
                value={tripType}
                onChange={(e) => setTripType(e.target.value)}
              >
                <option value="">הכל</option>
                {TRIP_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>

            <div style={styles.colSmall}>
              <label>רמת קושי</label>
              <select
                style={styles.input}
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value)}
              >
                <option value="">הכל</option>
                {DIFFICULTIES.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div style={styles.row}>
            <div style={styles.colSmall}>
              <label>יחידת משך</label>
              <select
                style={styles.input}
                value={durationUnit}
                onChange={(e) => setDurationUnit(e.target.value)}
              >
                <option value="">הכל</option>
                <option value="days">ימים</option>
                <option value="hours">שעות</option>
              </select>
            </div>

            <div style={styles.colSmall}>
              <label>משך מקסימלי</label>
              <input
                type="number"
                min="1"
                style={styles.input}
                placeholder="ללא הגבלה"
                value={maxDuration}
                onChange={(e) => setMaxDuration(e.target.value)}
              />
            </div>

            <div style={styles.colSmall}>
              <label>דירוג מינימלי</label>
              <select
                style={styles.input}
                value={minRating}
                onChange={(e) => setMinRating(e.target.value)}
              >
                <option value="">ללא סינון</option>
                <option value="4">4 כוכבים ומעלה</option>
                <option value="3">3 כוכבים ומעלה</option>
                <option value="2">2 כוכבים ומעלה</option>
                <option value="1">1 כוכב ומעלה</option>
              </select>
            </div>

            <div style={styles.colSmall}>
              <label>מיון לפי</label>
              <select
                style={styles.input}
                value={sort}
                onChange={(e) => setSort(e.target.value)}
              >
                <option value="newest">חדש ביותר</option>
                <option value="rating">דירוג גבוה</option>
                <option value="duration_asc">משך: מהקצר לארוך</option>
                <option value="duration_desc">משך: מהארוך לקצר</option>
              </select>
            </div>
          </div>

          <div style={{ display: "flex", gap: 10, marginTop: 6 }}>
            <button type="submit" style={styles.primaryBtn}>
              חפש
            </button>
            <button type="button" onClick={handleReset} style={styles.secondaryBtn}>
              איפוס סינונים
            </button>
          </div>
        </form>

        {error && <div style={styles.errorBox}>{error}</div>}

        <div style={styles.resultsHeader}>
          <span>נמצאו {total} מסלולים ציבוריים</span>
        </div>

        {loading ? (
          <p>טוען מסלולים...</p>
        ) : trips.length === 0 ? (
          <div style={styles.emptyBox}>
            <h3>לא נמצאו מסלולים מתאימים</h3>
            <p>נסי לשנות את מילות החיפוש או לאפס את הסינונים.</p>
            <button type="button" onClick={handleReset} style={styles.secondaryBtn}>
              איפוס סינונים
            </button>
          </div>
        ) : (
          <div style={styles.grid}>
            {trips.map((trip) => (
              <div key={trip.id} style={styles.tripCard}>
                <div style={styles.cardTop}>
                  <h3 style={{ margin: 0 }}>{trip.title}</h3>
                  <span style={styles.ratingBadge}>
                    ★ {Number(trip.average_rating || 0).toFixed(1)} ({trip.reviews_count})
                  </span>
                </div>
                <p style={styles.meta}>
                  <strong>יעד:</strong> {trip.destination} |{" "}
                  <strong>משך:</strong> {formatDuration(trip.duration_value, trip.duration_unit)}
                </p>
                <p style={styles.meta}>
                  <strong>סוג:</strong> {trip.trip_type || "כללי"} |{" "}
                  <strong>קושי:</strong> {trip.difficulty || "לא צוין"} |{" "}
                  <strong>תחבורה:</strong> {trip.transport}
                </p>
                {trip.stops_preview?.length > 0 && (
                  <p style={styles.preview}>
                    <strong>אטרקציות עיקריות:</strong> {trip.stops_preview.join(" • ")}
                  </p>
                )}
                <button
                  type="button"
                  onClick={() => handleSelectTrip(trip.id)}
                  style={styles.detailBtn}
                >
                  צפייה בפרטי המסלול
                </button>
              </div>
            ))}
          </div>
        )}

        {(detailLoading || selectedTrip) && (
          <div style={{ ...styles.card, marginTop: 24 }}>
            {detailLoading ? (
              <p>טוען פרטי מסלול...</p>
            ) : (
              <>
                <div style={styles.cardTop}>
                  <h2 style={{ margin: 0 }}>
                    {selectedTrip.title} – {selectedTrip.destination}
                  </h2>
                  <button
                    type="button"
                    onClick={() => setSelectedTrip(null)}
                    style={styles.secondaryBtn}
                  >
                    סגירה
                  </button>
                </div>
                <p style={styles.meta}>
                  משך: {formatDuration(selectedTrip.duration_value, selectedTrip.duration_unit)} •{" "}
                  סוג: {selectedTrip.trip_type || "כללי"} •{" "}
                  קושי: {selectedTrip.difficulty || "לא צוין"} •{" "}
                  תחבורה: {selectedTrip.transport}
                </p>

                {selectedTrip.stops?.length > 0 ? (
                  <ul style={{ paddingRight: 18, lineHeight: 1.7 }}>
                    {selectedTrip.stops.map((stop, idx) => (
                      <li key={idx}>
                        <strong>{stop.name || stop.location_name}</strong>
                        {stop.estimated_arrival ? ` (${stop.estimated_arrival})` : ""}
                        {stop.description ? ` – ${stop.description}` : ""}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p>אין תחנות מפורטות למסלול זה.</p>
                )}

                <TripReviews
                  tripId={selectedTrip.id}
                  destination={selectedTrip.destination}
                />
              </>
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
    padding: 24,
  },
  container: { maxWidth: 1120, margin: "0 auto" },
  header: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: 18,
  },
  link: { color: "#2563eb", textDecoration: "none", fontWeight: "bold" },
  card: {
    background: "#fff",
    padding: 20,
    borderRadius: 14,
    boxShadow: "0 4px 18px #0001",
    marginBottom: 18,
  },
  row: { display: "flex", gap: 12, flexWrap: "wrap", marginBottom: 8 },
  col: { flex: 2, minWidth: 200 },
  colSmall: { flex: 1, minWidth: 140 },
  input: {
    width: "100%",
    boxSizing: "border-box",
    padding: 10,
    marginTop: 6,
    border: "1px solid #d1d5db",
    borderRadius: 7,
  },
  primaryBtn: {
    background: "#2563eb",
    color: "#fff",
    border: "none",
    padding: "10px 20px",
    borderRadius: 8,
    cursor: "pointer",
    fontWeight: "bold",
  },
  secondaryBtn: {
    background: "#e5e7eb",
    color: "#1f2937",
    border: "none",
    padding: "10px 18px",
    borderRadius: 8,
    cursor: "pointer",
  },
  errorBox: {
    background: "#fef2f2",
    color: "#b91c1c",
    border: "1px solid #fecaca",
    padding: "10px 14px",
    borderRadius: 8,
    marginBottom: 14,
  },
  resultsHeader: { marginBottom: 12, color: "#334155", fontWeight: "bold" },
  emptyBox: {
    background: "#fff",
    padding: 32,
    borderRadius: 14,
    textAlign: "center",
    boxShadow: "0 4px 18px #0001",
  },
  grid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fill, minmax(300px, 1fr))",
    gap: 16,
  },
  tripCard: {
    background: "#fff",
    padding: 18,
    borderRadius: 12,
    border: "1px solid #e2e8f0",
    display: "flex",
    flexDirection: "column",
    gap: 6,
  },
  cardTop: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    gap: 8,
  },
  ratingBadge: {
    background: "#fef3c7",
    color: "#92400e",
    padding: "4px 8px",
    borderRadius: 999,
    fontSize: 13,
    fontWeight: "bold",
    whiteSpace: "nowrap",
  },
  meta: { margin: 0, fontSize: 14, color: "#475569" },
  preview: { margin: "4px 0", fontSize: 13, color: "#334155" },
  detailBtn: {
    marginTop: 8,
    padding: "9px 14px",
    background: "#eff6ff",
    color: "#1d4ed8",
    border: "1px solid #bfdbfe",
    borderRadius: 8,
    cursor: "pointer",
    fontWeight: "bold",
  },
};
