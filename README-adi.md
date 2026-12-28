# Branch: User Stories 3 and 16

## Setup
1. With the team, review and run `server/migrations/002_shared_preferences.sql` in a staging database first, then the shared Supabase SQL editor with team approval. It aligns with the existing `user_preferences` table used by Sari and adds a missing `full_name` column if needed. The superseded 001 migration is kept for history; 002 can preserve its existing preference data without overwriting shared-table rows. Verify schema types, unique user_id, RLS/grants and that a server-only credential has access; never expose it to the frontend.
2. After 002, review and apply `server/migrations/003_profile_notes.sql` (adds optional AI notes).
3. Keep the existing `.env` locally (never commit it). Supply SUPABASE_URL and SUPABASE_KEY as before. Optional: ENABLE_DEMO_LOGIN=true enables isolated temporary demo sessions, not shared real accounts.
4. Run `docker compose up --build` from the repository root. Open http://localhost:3000.
5. Test registration/sign-in with a dedicated test account, invalid password, direct profile access when logged out, logout, persistence after a new login, and changing preferences without affecting other accounts. Demo preferences are temporary.
6. Run backend tests inside the server container: `docker compose exec server python -m unittest discover -s tests -v`.

## Integration
Login and profile use an opaque bearer token. Tokens expire after 8 hours, are revoked on logout, and are held in server process memory (restart invalidates them; multi-worker production deployment requires a shared store). The app is a local-development implementation; production also needs HTTPS and rate limiting. New-trip initiation captures a copy of current preferences in sessionStorage under tripDraft for the future route-planning screen. Profile updates never write trip records. The full route planner must consume this draft when integrated; it is not implemented here.

The migration is not automatically executed. No database data or main-branch changes are made by this branch alone.


## Integration with Sari's branches (US 10 and 38)
- The server uses the shared `user_preferences` table rather than separate profile storage.
- Both `/api/preferences` and `/api/users/me/preferences` require the current user's bearer token. The latter accepts the onboarding form's existing fields, preserves omitted fields such as difficulty and trip type, and returns the expected save envelope.
- Session storage provides both the user object and token key. Only this branch was modified; resolving overlapping changes in Home, Profile, InitialPreferences, Register and main.py requires team review before merge. Do not include Sari's placeholder user ID or disable TLS verification. Sari's Profile requests must also send the bearer token when merged.
- Temporary trip changes must stay in trip state, never PUT to the profile endpoint.
- Run frontend test: `node client/tests/auth.test.mjs`. Server tests use a substitute database and do not prove live Supabase connectivity.

## AI Studio alignment (S1/S4/S5)
Orange styling, login, two isolated demo profiles, profile identity, editable interest chips, pace, difficulty, transport, accessibility and notes. The remember-email option stores only email, not credentials or tokens. Password reset requires a verified mail/reset flow and is not implemented. Saved trips and statistics depend on the team route module; no fictional data or dead route controls are displayed. AI notes are saved but the future AI planner must consume them. Existing preference values and max five interests remain compatible with the team contract.

## Local verification – 2026-12-28
- Frontend authentication tests passed in Node 22 via Docker.
- Backend unit tests: 7 passed in 6.432 seconds, using an isolated container without network access.
- Docker Compose built and started both client and server. Manual checks confirmed successful login, invalid-password rejection, profile preference updates and copying current preferences into a new trip draft.
- Full route-planner integration and live database schema verification remain pending; the above checks do not establish production readiness.

- Manual logout verification: after creating a trip draft and signing out, `sessionStorage.getItem("tripDraft")` returned `null` (reported by Adi).

## Main integration review (2026-12-28)
- Main now includes `/plan`, `TripPlanner.js`, `/api/trips/plan`, and profile GET/PATCH endpoints. Preserve these features during integration.
- Main uses JWT authentication while this branch uses opaque sessions. Agree on one server authentication contract before combining endpoints; preserve logout revocation and expiry tests. Avoid accepting arbitrary user IDs from clients.
- TripPlanner currently fetches profile preferences independently; integrate the tripDraft snapshot and keep temporary changes separate from saved profile preferences.
- Shared database schema was inspected read-only: integer users.id and user_preferences.user_id, unique user_id, and all fields required by this branch are present. Manual login and preference persistence across logout/login were reported successful. No schema migration was applied during this review.
- Resolve overlapping Home, Login, Profile, server/main.py and requirements.txt changes on an integration branch and rerun frontend/backend tests before merging. No merge performed.

## Integration candidate
Main planner and personal details incorporated; opaque session authentication retained (restart requires login). Planner uses a trip preference snapshot. Personal details remain a separate screen. Integration tests pending; do not merge until reviewed. Earlier read-only schema inspection statement is not independently verified in this review.

## Integrated local verification – 2026-12-28
- Backend: 8 tests passed in 6.754 seconds in an isolated Docker container; frontend authentication tests passed in Node 22 (reported by Adi).
- Docker Compose rebuilt and started. After configuring GEMINI_API_KEY locally in the ignored .env and recreating the server, the planner generated a one-day Jerusalem itinerary using saved preferences. Screenshots show three stops, arrival times, descriptions and a map with the selected stop.
- Adi reported that the saved public-transport preference remained unchanged after the temporary trip preference check, and that browser Back after logout returned to login.
- These results supersede the earlier pending local integration test status. Keep GEMINI_API_KEY server-side and never commit it. Production readiness, independent live schema verification, exact acceptance criteria (including password reset if required), and team review remain outstanding. No main merge or database migration performed.

## Sprint1 validation follow-up
See [acceptance criteria and test results](docs/sprint1-adi-validation.md) and [UML planning sources](docs/sprint1-adi-uml.md). These supplement, not replace, the team Wiki and acceptance review.

## Stage E – isolated integration and browser tests
Test plan: [docs/stage-e-adi-test-plan.md](docs/stage-e-adi-test-plan.md). From repository root, run:
```sh
docker compose -f docker-compose.e2e.yml run --build --rm tests
```
The separate test image builds React, starts the actual FastAPI app with fixture-only database and Gemini, runs 10 HTTP integration cases and 10 Playwright browser counterparts. No shared database keys are needed. The container has no external network at runtime. A non-zero result is failure; retain the terminal output as evidence. The Docker image/build and browser run are still unverified; HTTP suite passed locally on 2026-12-28 (10/10).
