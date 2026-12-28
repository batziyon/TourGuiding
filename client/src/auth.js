const BASE = process.env.REACT_APP_API_URL || "http://localhost:8000";

export function getUser() {
  try { return JSON.parse(sessionStorage.getItem("user") || "null"); }
  catch { return null; }
}

export function hasSession() {
  return Boolean(getUser()?.token);
}

export function clearSession() {
  // Remove legacy tokens left by the previous main-branch login.
  if (typeof localStorage !== "undefined") localStorage.removeItem("token");
  ["user", "token", "preferences", "tripDraft"].forEach(key => sessionStorage.removeItem(key));
}

export function saveSession(user) {
  clearSession();
  sessionStorage.setItem("user", JSON.stringify(user));
  // Compatibility with Sari's onboarding and trip-planning screens.
  if (user.token) sessionStorage.setItem("token", user.token);
}

export async function api(path, { authenticated = true, ...options } = {}) {
  const token = getUser()?.token;
  const headers = { "Content-Type": "application/json", ...options.headers };
  if (authenticated && token) headers.Authorization = "Bearer " + token;
  const response = await fetch(BASE + "/api" + path, { ...options, headers });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (authenticated && response.status === 401) {
      clearSession();
      window.location.replace("/login");
    }
    throw new Error(typeof data.detail === "string" ? data.detail : "הפעולה נכשלה. נסו שוב.");
  }
  return data;
}

export async function beginTrip() {
  const preferences = await api("/preferences");
  const draft = { preferences: JSON.parse(JSON.stringify(preferences)) };
  sessionStorage.setItem("tripDraft", JSON.stringify(draft));
  return draft;
}
