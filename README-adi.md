# Branch: User Stories 3 and 16

## Setup
1. With the team, review and run `server/migrations/001_user_preferences.sql` once in the shared Supabase SQL editor. It adds a JSON preferences column to the existing users table. Do not run it against a different project. Verify the server's database credential has the necessary permissions and keep it on the server only.
2. Keep the existing `.env` locally (never commit it). Supply SUPABASE_URL and SUPABASE_KEY as before. Optional: ENABLE_DEMO_LOGIN=true enables isolated temporary demo sessions, not shared real accounts.
3. Run `docker compose up --build` from the repository root. Open http://localhost:3000.
4. Test registration/sign-in with a dedicated test account, invalid password, direct profile access when logged out, logout, persistence after a new login, and changing preferences without affecting other accounts. Demo preferences are temporary.
5. Run backend tests inside the server container: `docker compose exec server python -m unittest discover -s tests -v`.

## Integration
Login and profile use an opaque bearer token. Tokens expire after 8 hours, are revoked on logout, and are held in server process memory (restart invalidates them; multi-worker production deployment requires a shared store). The app is a local-development implementation; production also needs HTTPS and rate limiting. New-trip initiation captures a copy of current preferences in sessionStorage under tripDraft for the future route-planning screen. Profile updates never write trip records. The full route planner must consume this draft when integrated; it is not implemented here.

The migration is not automatically executed. No database data or main-branch changes are made by this branch alone.
