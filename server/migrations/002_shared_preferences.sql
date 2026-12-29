-- Review with the team; run in a staging database first.
-- Additive migration. Never deletes or replaces existing user data.
begin;
alter table public.users add column if not exists full_name text;
-- Existing rows may lack a name: use email in the application until updated.
-- Reuse Sari's canonical table, with exactly the same id type as public.users.
do $$
declare id_type text;
begin
  if to_regclass('public.user_preferences') is null then
    select format_type(atttypid, atttypmod) into id_type
    from pg_attribute where attrelid = 'public.users'::regclass
      and attname = 'id' and not attisdropped;
    execute format('create table public.user_preferences (user_id %s primary key references public.users(id) on delete cascade)', id_type);
  end if;
end $$;
alter table public.user_preferences
  add column if not exists interests text[] not null default '{}',
  add column if not exists trip_type text not null default 'עצמאי',
  add column if not exists difficulty text not null default 'בינוני',
  add column if not exists transport text not null default 'רכב',
  add column if not exists pace text not null default 'בינוני',
  add column if not exists budget text not null default 'בינוני',
  add column if not exists accessibility text not null default 'ללא דרישות מיוחדות';
create unique index if not exists user_preferences_user_id_unique on public.user_preferences(user_id);
-- If the previous migration was applied, preserve legacy values for users who
-- have no row in the shared table. Existing shared-table rows are authoritative.
-- Interests can be either jsonb or text[] in an existing team schema.
do $$
begin
  if exists (select 1 from information_schema.columns where table_schema='public' and table_name='users' and column_name='preferences') then
    insert into public.user_preferences (user_id, interests, trip_type, difficulty, transport, pace, budget, accessibility)
    select u.id, p.interests, coalesce(p.trip_type,'עצמאי'), coalesce(p.difficulty,'בינוני'),
      coalesce(p.transport,'רכב'), coalesce(p.pace,'בינוני'), coalesce(p.budget,'בינוני'), coalesce(p.accessibility,'ללא דרישות מיוחדות')
    from public.users u
    cross join lateral jsonb_populate_record(null::public.user_preferences,
      jsonb_build_object('interests', coalesce(u.preferences->'interests','[]'::jsonb),
        'trip_type', coalesce(u.preferences->>'tripType','עצמאי'),
        'difficulty', coalesce(u.preferences->>'difficulty','בינוני'),
        'transport', coalesce(u.preferences->>'transport','רכב'),
        'pace', coalesce(u.preferences->>'pace','בינוני'),
        'budget', coalesce(u.preferences->>'budget','בינוני'),
        'accessibility', coalesce(u.preferences->>'accessibility','ללא דרישות מיוחדות'))) p
    where u.preferences <> '{}'::jsonb
    on conflict (user_id) do nothing;
  end if;
end $$;
-- Browser clients must not access custom-auth data directly;
-- verify existing policies and grants with team before applying.
alter table public.user_preferences enable row level security;
commit;
