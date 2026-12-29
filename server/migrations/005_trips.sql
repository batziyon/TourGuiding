create table if not exists public.trips (
  id bigserial primary key,
  user_id bigint not null references public.users(id) on delete cascade,
  destination text not null,
  duration_value integer not null,
  duration_unit text not null,
  transport text not null,
  is_fallback boolean not null default false,
  stops jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now()
);

grant select, insert, update, delete on table public.trips to authenticated, anon, service_role;
grant usage, select on sequence public.trips_id_seq to authenticated, anon, service_role;
