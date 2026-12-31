# Sprint 2 — US35 & US41 (Adi)

## Implementation
- US35: choose a stop, request nearby suggestions, filter for trip-specific interests, difficulty and accessibility (where specified), choose a replacement, or cancel. Local candidates use a distance radius; Gemini suggestions are explicitly labelled unverified. No-match and request failures do not change the draft.
- US41: add a suggested stop, filter by day, reorder within a day or move a stop to another day, confirm deletion, recalculate arrival and transfer estimates, update the map/route overview, save and reopen a private trip with the same account. Travel estimates are not real-time navigation.
- A draft is separate from the stored version; a failed or stale save does not overwrite it. Only a registered owner can save or reopen a private route.
- US68 compatibility: builds on main after Sari's merged PR #6. The existing trips primary key and review foreign keys are preserved. The existing reviews router and TripReviews component were not changed. The is_public flag defaults to false for US73, and a route edit does not change publication status.

## Installation / deployment gate
1. In a staging Supabase project, check that migrations 004_trip_reviews.sql and 005_trips.sql are present.
2. Verify the application backend uses a server-only Supabase service_role credential. Do not expose it to React or commit it. The app uses its own bearer sessions, not Supabase Auth; granting direct access to anon/authenticated would bypass ownership.
3. Apply 006_trips_catalog.sql (US73) followed by 007_route_editor.sql (US35/41, previously 006_route_editor.sql) in staging. It adds fields and indexes, preserves existing rows and review references, and restricts direct database access to the server. Check planning/reviews/save with the actual staging database before applying to production. Never run a migration against production without team approval.
4. Rebuild client/server. Install updated server requirements (including PyJWT, already imported in main).

## Verification (29.12.2026)
- React optimized production build: passed.
- node --test client/tests/routeEditor.test.mjs: 4/4 passed.
- python -m unittest discover -s server/tests -v: 18/20 passed, including all 6 new tests. Two legacy fallback tests already fail on the unchanged main baseline (12/14 passed): they expect error codes 502/503, but current main returns a successful local fallback (200).
- python e2e/test_route_editor_http.py: passed with the actual FastAPI app, isolated Supabase/Gemini fixtures, login, plan, review, replacement, save, simulated DB failure, re-login, and account isolation.
- Browser E2E not executed successfully: the local Chromium executable is missing. Live external Gemini/Supabase and provider navigation were not tested.
- Before merging: verify the migration and credentials on staging, manually check all UI actions/OSM map, confirm Sari's reviews, and review the updated fallback tests with the team.

No production data was written. No live DB migration or main merge was performed.

## Follow-up verification (30.12.2026)
- Updated both legacy planner tests to check the current local fallback contract instead of expecting an unconditional AI error.
- Verified exactly three failed AI attempts lead to a valid, persisted, explicitly marked fallback route; preference filtering and temporary preference isolation are tested.
- Added separate tests for no local destination (404) and an unexpected fallback-provider failure (502); neither creates a saved trip. Tests use an in-memory trips table.
- Backend suite: 22/22 passed with the repository's server requirements. JavaScript: 4/4 passed. Isolated FastAPI integration script: passed again.
- Only test code and documentation changed in this follow-up. The original staging, production database and real browser verification gates remain.

## Supabase schema audit and migration rehearsal (30.12.2026)
- The connected TourGuiding project is healthy. No development database branch is present.
- The live trips table lacked all eight editor columns. Read-only integrity checks found 15 trips, 6 reviews, zero orphan reviews, and all stops represented as JSON arrays. The current database has a review trip_id association but no enforced foreign key from trip_reviews.trip_id to trips.id; no existing relationship or review data was changed.
- Hardened migration 006 to revoke all direct client table/sequence grants (including TRUNCATE), retain server-only service_role access, and notify PostgREST to reload the schema.
- Rehearsed the migration on isolated PostgreSQL (PGlite), using synthetic data shaped like the observed database: verified existing IDs/reviews and defaults, service_role read/insert/update, owner/revision predicates, anon/authenticated access denied, and idempotency.
- The shared database update did not run: explicit approval to alter the only shared database is required. A read-only recheck confirmed that no editor columns were added and row counts remain unchanged. Live SQL integration and browser verification remain pending.

## Shared Supabase migration applied and verified (30.12.2026)
- After explicit user approval, migration `route_editor_us35_us41` ran successfully on TourGuiding (migration version `20261230092244`).
- Verified all eight new non-null columns/defaults and both indexes. RLS remains enabled; anon/authenticated have no direct table or sequence access and service_role retains backend access. Existing 15 trips are private/unsaved with revision 0.
- Actual PostgreSQL rollback-only integration test as service_role passed: inserted a temporary private trip and associated review, replaced a stop and saved the same ID, retrieved the saved data, checked owner and stale-revision filters, verified the review association, and rolled back every temporary write. The post-test database still has 15 trips, 6 reviews and zero orphan reviews.
- Supabase performance advisor no longer reports the missing trips user_id index; newly created indexes may be listed as unused until the application runs.
- Existing advisories on review trigger search_path and rls_auto_enable were not changed; the missing review trip_id foreign key is a separate follow-up. RLS without policies is intentional for the server-only trips access model.
- The migration is live; code remains on draft PR #7. Real browser / deployed application verification is still pending. Each running backend must use the server-only service_role credential (do not share or embed it in the client). No main merge performed.

## Chromium browser regression (30.12.2026)
- Rebuilt optimized React frontend against the exact feature-branch source. A Chromium executable was installed and used with Playwright; the browser test passed, including a second expanded run.
- Added reproducible `e2e/test_route_editor_browser.py`. It exercises actual React and FastAPI with an isolated in-memory database and deterministic AI fixtures: login, generation, review creation, no-match/cancel, replace, marker coordinates and arrival time, add, reorder, day/map filter, move day, cancel/confirm deletion, save, simulated save outage (the persisted version is unchanged), UI logout and fresh login, restored review/trip ID, and account isolation.
- External requests, including map tiles, were blocked intentionally in the browser fixture; map marker URL/coordinates and the route overview were verified, not external tile loading or actual Gemini suggestions. The shared Supabase migration and transactional service_role verification were performed separately and passed. A single end-to-end session against the shared Supabase/Gemini and external maps has not been run: no server-only live credentials/configured deployed URL were available in this test environment.
- Run locally with a configured test account and private server credentials to verify live services before final acceptance. No writes were made to the shared database by the browser tests; no merge performed.


## US68 + US73 integration and migration order (31.12.2026)
- Both Sari PRs (#6 reviews, #8 catalog) are incorporated. The only textual conflict was at the end of server/main.py. Both routers are registered once, with the specific route-editor paths before the catalog's dynamic GET /trips/{trip_id} so GET /trips/saved is not intercepted. The home page retains links for both personal saved routes and the public catalog.
- Retain Sari's 006_trips_catalog.sql and renumber the editor script to 007_route_editor.sql for future clean installations. The editor migration sets defaults and NOT NULL on trip_type/difficulty even if the catalog migration created them as nullable; it fills only missing values and keeps explicit metadata, public flags, trip IDs, ratings and review rows. The shared database already has the target schema: no new production migration or data changes were needed. The applied history entry 20261230092244 is unchanged.
- Local PGlite (PostgreSQL) rehearsal: 005 → 006 catalog → 007 editor, replay 007, preserve existing public/private trips and reviews, backfill missing defaults, verify RLS and service-role-only trip-table access, owner/version guarded updates. Passed.
- Shared database read-only verification: 19 trips (5 public), 6 reviews, no orphan reviews, no missing type/difficulty defaults, shared fields and RLS/grants in place.
- React production build, 22 Python unit tests, 5 JavaScript tests, original HTTP integration and new combined catalog HTTP integration passed. Reproducible tests: python e2e/test_catalog_combined.py; for browser, run e2e/catalog_integration_fixture.py and e2e/serve_client.py then python e2e/test_catalog_browser.py. The combined HTTP test verifies public listing, all filters, normalized duration/rating sorting, private access, saved-route priority, preserving ID/title/publication/reviews after edit, search refresh, and create/edit/delete review operations.
- Team approval to merge after isolated tests was confirmed by Adi on 31.12.2026, with the full live Supabase/Gemini/external map test explicitly deferred. External-service validation is still needed before final acceptance; do not mark it as executed.
- Both browser scripts passed against the combined build in isolated Chromium: route editing and review compatibility, catalog home navigation/search/duration sorting/detail/reviews/empty/reset, and saved route access. Map tiles and the live AI/database were not contacted.
