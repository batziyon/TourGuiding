import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

const store = new Map();
globalThis.sessionStorage = {
  getItem: k => store.get(k) ?? null,
  setItem: (k, v) => store.set(k, v),
  removeItem: k => store.delete(k)
};
const source = readFileSync(new URL("../src/auth.js", import.meta.url), "utf8");
const { saveSession, clearSession, beginTrip } = await import("data:text/javascript," + encodeURIComponent(source));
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
