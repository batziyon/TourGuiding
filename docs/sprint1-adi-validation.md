# Sprint1 — US3 and US16 — verification
Sprint1 (21–27 December 2026); verification follow-up 28 December 2026.
Scope: Adi's feature/adi-stories-3-16; no edits to other team branches.

## Acceptance criteria

| Story | Criterion | Evidence |
|---|---|---|
| 3 | Login by email/password | PASS: manual success reported by Adi; API normalized email and valid credentials tested. |
| 3 | Invalid credentials, invalid email, empty fields | PASS: API invalid/empty/missing input and unknown account; manual wrong password reported. UI validates required fields before sending. |
| 3 | User identity on home page | PASS: manual home/profile opened; API /me returns correct identity without password. |
| 3 | Logout and no access after logout | PASS: API revocation and expiration; client clears session, legacy token, draft; protected routes require session. Manual Back returned to login before this follow-up. |
| 3 | Optional demo login | PASS in isolated API tests: enabled/disabled, two distinct demo profiles and isolated preferences. Live browser demo verification still pending. |
| 16 | Load and edit saved profile preferences | PASS: API persistence and user isolation; valid field contract, invalid value rejection; manual preference save reported. |
| 16 | Confirmation of save | Client displays success only after API success; test confirms failed save is rejected. Manual save reported. |
| 16 | Retain preferences after logout/login | PASS: API persistence and manual user report. |
| 16 | New trips inherit saved preferences | PASS: client copies a draft snapshot; isolated API test generates three mocked stops using saved preferences. Adi reported live planner worked before this follow-up. |
| 16 | Temporary preferences do not alter permanent defaults or existing routes | PASS for tested contract: mocked planner temporary transport does not modify stored defaults; original result unchanged; snapshot isolation tested. Adi reported permanent transport remained unchanged. Persisted historical route records not verified (saved-route module separate). |

## Executed in isolation on Dec 28
- Backend: `PYTHONPATH=/tmp/tg-review-deps python -m unittest discover -s server/tests -v` — 11/11 PASS, 13.205 s, in-memory database and mocked Gemini in planner test.
- Frontend: `node client/tests/auth.test.mjs` — all three groups PASS (snapshot/session, auth rejection/redirect, legacy token clearing and failed save).
- `python -m compileall -q server` — PASS.
- Integration: personal-details GET/PATCH, identity refresh, duplicate email rejection, user isolation and logout protection pass in API tests. Planner only submits after preferences loaded. Main's personal details and planner code reviewed; unified opaque session chosen on this branch to retain logout revocation (server restart causes re-login); team must review tradeoff vs main's JWT design.
- Frontend production build: `npm install --no-audit --no-fund` then `npm run build` — compiled successfully (React production bundle). No generated build files or dependency lockfile committed.
- Prior local live checks reported by Adi are documented in README-adi.md; this follow-up did not independently run live Supabase/Gemini or end-to-end browser checks.
- Password reset: deferred by request; not in the previously inspected US3 acceptance criteria. The prototype's button explicitly reports unavailability. Do not mark as implemented.
- US10/38 branches and feature/batziyon remain unmerged, not changed. Shared preferences API contract tested, but full integration with their unmerged UI requires team review.

## Azure DevOps evidence to transfer (when authenticated)
- US3 / Task 105: report tests above; manual demo check pending.
- US16 / Task 110: report tests above and remaining saved-route integration evidence.
- Task 109: test that new generated trip uses a snapshot and temporary changes leave profile intact; review saved route module when available.
- Verify task status and record actual hours only from the team/user; do not invent hours.
- Keep stories Active until team acceptance and review; PR 3 must remain open until approved.
- Verify Sprint1 use case + activities in the existing Wiki page "UML sprint planning"; see companion UML source. Keep team approval and date accurate.
- Check required Azure queries, dashboards/graphs, and submission rubric through stage E after access is restored.

## Merge readiness follow-up — 29 December 2026

Validation was repeated from the GitHub PR #3 head and its compatibility fix:
- Backend: 14/14 isolated tests, including legacy preference compatibility, account isolation, authenticated profile editing, trip snapshots and bounded AI retry/error behavior.
- Frontend: three authentication/snapshot test groups passed; production React build and Python compilation passed.
- HTTP integration: 10/10 scenarios passed using the actual FastAPI endpoints with isolated test DB and deterministic Gemini fixture.
- Browser integration: 10/10 Playwright scenarios passed on the production bundle, including demo login, logout/back navigation, persistence, isolation and temporary preferences.
- Additional local fixture checks: registration to protected onboarding, initial preferences appearing in US16, US13 profile updates preserving preferences and duplicate registration rejection passed.
- Read-only live Supabase schema check: required tables, columns, user IDs, unique indexes and RLS flags present. A legacy preference record contained incompatible categorical values. The read path now normalizes old values using valid defaults/choices only when validation fails; new writes remain strictly validated. A regression test confirms the database record is not changed on read.
- The team representative confirmed approval of the merge and of opaque sessions (logout revocation; server restart requires new login). This is user-reported team approval, not a GitHub peer review.

Limits: isolated tests use synthetic accounts and mock database/AI responses. The actual live Gemini service and live application writes were not tested in this run. No database changes were made. Separate branches for US10, US38 and the saved-route module require their own review and merge; this PR does not merge those branches or close their stories. Azure DevOps status must be reconciled by the team.
