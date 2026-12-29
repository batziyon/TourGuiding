import React, { useCallback, useEffect, useState } from "react";
import { api, getUser } from "../auth";

function StarRating({ value, onChange, readOnly = false }) {
  return (
    <div style={{ display: "inline-flex", gap: 4 }} aria-label="דירוג כוכבים">
      {[1, 2, 3, 4, 5].map((star) => {
        const active = star <= value;
        return (
          <button
            key={star}
            type="button"
            disabled={readOnly}
            onClick={() => !readOnly && onChange?.(star)}
            style={{
              background: "none",
              border: "none",
              cursor: readOnly ? "default" : "pointer",
              fontSize: 22,
              padding: 0,
              color: active ? "#f5b301" : "#cbd5e1",
            }}
            aria-label={`${star} כוכבים`}
          >
            ★
          </button>
        );
      })}
    </div>
  );
}

export default function TripReviews({ tripId, destination = "" }) {
  const sessionUser = getUser();
  const currentUserId =
    sessionUser?.userId ?? sessionUser?.user_id ?? sessionUser?.id ?? null;
  const isLoggedIn = Boolean(sessionUser?.token);

  const [summary, setSummary] = useState({
    average_rating: 0,
    reviews_count: 0,
    reviews: [],
  });
  const [rating, setRating] = useState(5);
  const [reviewText, setReviewText] = useState("");
  const [editingReviewId, setEditingReviewId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const cleanDestination = (destination || "").trim();

  const fetchReviews = useCallback(async () => {
    if (!tripId && !cleanDestination) return;
    setLoading(true);
    setError("");
    try {
      const endpoint = cleanDestination
        ? `/destinations/${encodeURIComponent(cleanDestination)}/reviews`
        : `/trips/${tripId}/reviews`;
      const data = await api(endpoint, { authenticated: false });
      setSummary(data);
    } catch (err) {
      setError(err.message || "שגיאה בטעינת הביקורות.");
    } finally {
      setLoading(false);
    }
  }, [tripId, cleanDestination]);

  useEffect(() => {
    fetchReviews();
  }, [fetchReviews]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!isLoggedIn) {
      setError("יש להתחבר כדי לדרג או לכתוב ביקורת.");
      return;
    }

    setSubmitting(true);
    setError("");
    setNotice("");

    try {
      const isEditing = editingReviewId !== null;
      const path = isEditing
        ? `/reviews/${editingReviewId}`
        : `/trips/${tripId}/reviews`;
      const method = isEditing ? "PATCH" : "POST";

      await api(path, {
        method,
        body: JSON.stringify({
          rating,
          review_text: reviewText,
        }),
      });

      setEditingReviewId(null);
      setReviewText("");
      setRating(5);
      setNotice(
        isEditing ? "הביקורת עודכנה בהצלחה." : "הדירוג והביקורת נשמרו בהצלחה."
      );
      await fetchReviews();
    } catch (err) {
      setError(err.message || "שמירת הביקורת נכשלה. נסו שוב.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleEditStart = (review) => {
    setEditingReviewId(review.id);
    setRating(review.rating);
    setReviewText(review.review_text || "");
    setError("");
    setNotice("");
  };

  const handleDelete = async (reviewId) => {
    if (!isLoggedIn) return;
    setError("");
    setNotice("");

    try {
      await api(`/reviews/${reviewId}`, { method: "DELETE" });
      if (editingReviewId === reviewId) {
        setEditingReviewId(null);
        setReviewText("");
        setRating(5);
      }
      setNotice("הביקורת נמחקה בהצלחה.");
      await fetchReviews();
    } catch (err) {
      setError(err.message || "מחיקת הביקורת נכשלה. נסו שוב.");
    }
  };

  return (
    <section dir="rtl" style={{ marginTop: 24 }}>
      <h3>
        דירוגים וביקורות{cleanDestination ? ` – ${cleanDestination}` : ""}
      </h3>

      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 10,
          marginBottom: 12,
        }}
      >
        <StarRating value={Math.round(summary.average_rating)} readOnly />
        <strong>{Number(summary.average_rating || 0).toFixed(1)} / 5</strong>
        <span>({summary.reviews_count} ביקורות)</span>
      </div>

      {error && (
        <div role="alert" style={{ color: "#b91c1c", marginBottom: 8 }}>
          {error}
        </div>
      )}
      {notice && (
        <div style={{ color: "#15803d", marginBottom: 8 }}>{notice}</div>
      )}

      {isLoggedIn ? (
        <form
          onSubmit={handleSubmit}
          style={{ display: "grid", gap: 8, marginBottom: 16 }}
        >
          <div>
            <label style={{ marginLeft: 8 }}>הדירוג שלך:</label>
            <StarRating value={rating} onChange={setRating} />
          </div>
          <textarea
            rows={3}
            maxLength={2000}
            placeholder="כתבי חוות דעת על המסלול (אופציונלי)..."
            value={reviewText}
            onChange={(e) => setReviewText(e.target.value)}
          />
          <div style={{ display: "flex", gap: 8 }}>
            <button type="submit" disabled={submitting}>
              {submitting
                ? "שומר..."
                : editingReviewId !== null
                ? "עדכן ביקורת"
                : "פרסם דירוג וביקורת"}
            </button>
            {editingReviewId !== null && (
              <button
                type="button"
                onClick={() => {
                  setEditingReviewId(null);
                  setReviewText("");
                  setRating(5);
                }}
              >
                ביטול עריכה
              </button>
            )}
          </div>
        </form>
      ) : (
        <p>התחברי כדי להוסיף דירוג או ביקורת.</p>
      )}

      {loading ? (
        <p>טוען ביקורות...</p>
      ) : summary.reviews.length === 0 ? (
        <p>עדיין אין ביקורות ליעד זה.</p>
      ) : (
        <ul style={{ listStyle: "none", padding: 0, display: "grid", gap: 10 }}>
          {summary.reviews.map((rev) => {
            const isOwner =
              currentUserId !== null &&
              Number(rev.user_id) === Number(currentUserId);
            return (
              <li
                key={rev.id}
                style={{
                  border: "1px solid #e2e8f0",
                  borderRadius: 8,
                  padding: 12,
                }}
              >
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                  }}
                >
                  <StarRating value={rev.rating} readOnly />
                  <small>משתמש #{rev.user_id}</small>
                </div>
                {rev.review_text && (
                  <p style={{ margin: "8px 0 0" }}>{rev.review_text}</p>
                )}
                {isOwner && (
                  <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
                    <button type="button" onClick={() => handleEditStart(rev)}>
                      עריכה
                    </button>
                    <button type="button" onClick={() => handleDelete(rev.id)}>
                      מחיקה
                    </button>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
