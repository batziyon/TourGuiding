-- Apply only after 002, with team approval in a staging database first.
begin;
alter table public.user_preferences add column if not exists notes text not null default '';
commit;
