-- Apply once in the shared Supabase SQL editor, after team approval.
-- Uses the existing users table, preserving all rows and trip records.
alter table public.users
  add column if not exists preferences jsonb not null default '{}'::jsonb;
