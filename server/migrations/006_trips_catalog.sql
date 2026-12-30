alter table public.trips
  add column if not exists is_public boolean not null default false,
  add column if not exists title text,
  add column if not exists trip_type text,
  add column if not exists difficulty text;

create index if not exists idx_trips_is_public on public.trips (is_public);
create index if not exists idx_trips_destination on public.trips (destination);
create index if not exists idx_trips_trip_type on public.trips (trip_type);
create index if not exists idx_trips_difficulty on public.trips (difficulty);
