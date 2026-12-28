# Stage E – Sprint1 – test plan for US3 and US16

Scope: Adi's branch only. All ten cases below exercise actual HTTP endpoints of the application with an isolated in-memory Supabase substitute and deterministic Gemini substitute. Browser counterparts exercise the built React UI and the same FastAPI server. Fixture accounts: one@example.com (Test One), two@example.com (Test Two), password testpass123 (test-only, never a real credential). No production data or external API calls. Each browser case uses a fresh context. The fixture server is recreated per full run.

| ID / linked story | Preconditions and test data | Steps → expected outcome (each step) | Postcondition |
|---|---|---|---|
| E01 / US3 | Logged out; fixture One exists | Enter valid email/password → values accepted; submit → home; check greeting → Test One only, no password data | Valid session |
| E02 / US3 | Logged out; One exists; wrong password | Enter email and bad password → form accepts input; submit → error and remains on login | No session |
| E03 / US3 | Logged out; blank fields | Submit empty form → missing-field warning; API checks blank email and blank password → 400/401 | No session |
| E04 / US3 | Logged out; invalid email | Enter invalid, valid fixture password → form holds values; submit → email error; API returns 400 | No session |
| E05 / US3 | Logged out; One exists | Open profile directly → login; log in → home; open profile → identity displayed; log out → login; Back → login; reuse token against /me → 401 | Session and draft cleared |
| E06 / US3 | Demo enabled; no session | Choose family demo → home greeting family; open profile → family trip type; request separate solo demo → distinct ID | Temporary independent session |
| E07 / US16 | One logged in; profile loaded | Select public transport and notes → selections updated; save → confirmation; reload → notes and selection retained; GET preferences → same values | Fixture preferences persisted |
| E08 / US16 | Two distinct fixture accounts | One selects walking and saves → confirmation; logout/login One → walking retained; logout/login Two → walking not selected; API confirms Two unchanged | Preferences belong to respective account |
| E09 / US16 | Logged in; profile loaded | Clear interests → no selections; select five → all selected; select sixth → warning and five remain; send six via API → 422 and prior saved values unchanged | No invalid preferences persisted |
| E10 / US16 | One logged in, planner available | Save public transport → confirmation; home then new trip → saved transport shown; plan Jerusalem (1 day) → three fixture stops with public transport; choose temporary walking and re-plan → walking; return to profile → public transport still selected | Permanent preferences unchanged; saved historical routes not covered |

## Execution evidence – 2026-12-28
- HTTP integration: 10/10 passed (3.380 s). Actual FastAPI server via loopback HTTP; isolated test data and deterministic AI. See `e2e/http_integration.py`.
- Browser: implemented ten Playwright cases in `e2e/run.mjs`; attempted launch, but Chromium executable absent from execution environment. No browser PASS claim. Run via Docker Compose; image build and browser execution still require verification on a Docker-enabled machine.
- Previous supporting unit tests (11), client checks, and production build: see `docs/sprint1-adi-validation.md`.
- Existing prior manual live checks: login, invalid password, save/relogin, Jerusalem route, temporary preference separation, logout. They do not replace an automated browser run or full-team integration.
- Stage E Azure Test Case work items, Test Case–User Story query, Wiki run evidence, bug tracking and team acceptance still require completion/verification. No invented test results or automatic story closure.
