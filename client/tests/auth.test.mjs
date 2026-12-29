import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

const store = new Map();
globalThis.sessionStorage = {
  getItem: k => store.get(k) ?? null,
  setItem: (k, v) => store.set(k, v),
  removeItem: k => store.delete(k)
};
const source = readFileSync(new URL("../src/auth.js", import.meta.url), "utf8");
const { saveSession, clearSession, beginTrip, hasSession } = await import("data:text/javascript," + encodeURIComponent(source));
saveSession({token:"test-token"});
assert.equal(store.get("token"), "test-token");
let prefs = {difficulty:"קל",interests:["אוכל"]};
globalThis.fetch = async (_url, opts) => {
  assert.equal(opts.headers.Authorization, "Bearer test-token");
  return {ok:true,json:async()=>prefs};
};
await beginTrip();
const first = JSON.parse(store.get("tripDraft"));
prefs.difficulty = "קשה";
prefs.interests.push("תרבות");
assert.deepEqual(JSON.parse(store.get("tripDraft")),first);
const second = await beginTrip();
assert.equal(first.preferences.difficulty,"קל");
assert.equal(second.preferences.difficulty,"קשה");
clearSession();
assert.equal(store.size,0);
assert.equal(store.get("token"), undefined);
console.log("Trip snapshot defaults and session clearing passed");
const { api, getUser } = await import(
  "data:text/javascript," + encodeURIComponent(source)
);


// Test: Replace previous session
saveSession({ token: "old-token" });
store.set("tripDraft", "old draft");


saveSession({ token: "new-token" });


assert.equal(getUser().token, "new-token");
assert.equal(store.has("tripDraft"), false);


// Test: Expired session
let redirected = null;


globalThis.window = {
  location: {
    replace: path => {
      redirected = path;
    }
  }
};


globalThis.fetch = async (_url, opts) => {
  assert.equal(
    opts.headers.Authorization,
    "Bearer new-token"
  );


  return {
    ok: false,
    status: 401,
    json: async () => ({
      detail: "Session expired"
    })
  };
};


await assert.rejects(
  api("/preferences"),
  /Session expired/
);


assert.equal(store.size, 0);
assert.equal(redirected, "/login");


// Test: Invalid login
redirected = null;


globalThis.fetch = async (_url, opts) => {
  assert.equal(opts.headers.Authorization, undefined);


  return {
    ok: false,
    status: 401,
    json: async () => ({
      detail: "Invalid credentials"
    })
  };
};


await assert.rejects(
  api("/login", {
    method: "POST",
    authenticated: false
  }),
  /Invalid credentials/
);


assert.equal(redirected, null);


console.log("All authentication tests passed");

// US3: old main-branch tokens cannot grant access after logout.
const oldStore = new Map([["token", "legacy-token"], ["tourguidingRememberedEmail", "test@example.com"]]);
globalThis.localStorage = { removeItem: key => oldStore.delete(key) };
assert.equal(hasSession(), false);
saveSession({token: "active-token"});
assert.equal(hasSession(), true);
clearSession();
assert.equal(hasSession(), false);
assert.equal(oldStore.has("token"), false);
assert.equal(oldStore.has("tourguidingRememberedEmail"), true);

// US16: failed persistence must surface as an error.
globalThis.fetch = async () => ({ok:false, status:500, json:async()=>({detail:"save failed"})});
await assert.rejects(api("/preferences", {method:"PUT",body:"{}"}), /save failed/);
console.log("Protected-route state, legacy logout and failed preference save passed");
