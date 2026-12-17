-- Paste into the Supabase SQL editor.
-- Testers can insert a row. They cannot read, change, or delete anyone else's row.
-- Creator Ops reads submissions through the app server, not through this anon key.

create table if not exists public.usability_tests (
  id uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now(),
  language text,
  participant_id text,
  completed text,
  minutes integer,
  q1 smallint,
  q2 smallint,
  q3 smallint,
  q4 smallint,
  q5 smallint,
  q6 smallint,
  q7 smallint,
  d1 text,
  d2 text,
  d2_note text,
  d3 text,
  d4 text,
  d4_why text,
  page text,
  user_email text,
  answers_json jsonb,
  constraint usability_tests_completed_chk
    check (completed is null or completed in ('yes', 'partial', 'no')),
  constraint usability_tests_minutes_chk
    check (minutes is null or (minutes >= 0 and minutes <= 240)),
  constraint usability_tests_q1_chk check (q1 is null or q1 between 1 and 5),
  constraint usability_tests_q2_chk check (q2 is null or q2 between 1 and 5),
  constraint usability_tests_q3_chk check (q3 is null or q3 between 1 and 5),
  constraint usability_tests_q4_chk check (q4 is null or q4 between 1 and 5),
  constraint usability_tests_q5_chk check (q5 is null or q5 between 1 and 5),
  constraint usability_tests_q6_chk check (q6 is null or q6 between 1 and 5),
  constraint usability_tests_q7_chk check (q7 is null or q7 between 1 and 5)
);

alter table public.usability_tests enable row level security;

revoke all on table public.usability_tests from anon, authenticated;
grant insert on table public.usability_tests to anon, authenticated;

drop policy if exists "usability_tests_insert" on public.usability_tests;
create policy "usability_tests_insert"
  on public.usability_tests
  for insert
  to anon, authenticated
  with check (true);
