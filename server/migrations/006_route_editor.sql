-- US35/41. Apply after 005_trips.sql in staging, then with team approval.
-- Keep existing trip IDs and all review rows; no rows are deleted.
begin;
alter table public.trips
  add column if not exists is_saved boolean not null default false,
  add column if not exists is_public boolean not null default false,
  add column if not exists start_time text not null default '09:00',
  add column if not exists preferences jsonb not null default '{}'::jsonb,
  add column if not exists trip_type text not null default 'עצמאי',
  add column if not exists difficulty text not null default 'בינוני',
  add column if not exists revision integer not null default 0,
  add column if not exists updated_at timestamptz not null default now();

create index if not exists trips_owner_saved_idx on public.trips(user_id, is_saved, updated_at desc);
create index if not exists trips_public_idx on public.trips(is_public, destination) where is_public;

-- The application uses its own bearer sessions, not Supabase Auth identities.
-- The server must use a server-only service_role credential (never React).
-- Ordinary API access remains through the owner-checked FastAPI endpoints.
alter table public.trips enable row level security;
revoke all privileges on table public.trips from anon, authenticated, public;
revoke all privileges on sequence public.trips_id_seq from anon, authenticated, public;
grant select, insert, update, delete on table public.trips to service_role;
grant usage, select on sequence public.trips_id_seq to service_role;
notify pgrst, 'reload schema';
commit;
