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
  q8 smallint,
  q9 smallint,
  q10 smallint,
  q11 smallint,
  q12 smallint,
  q13 smallint,
  q14 smallint,
  q15 smallint,
  q16 smallint,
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
  constraint usability_tests_q7_chk check (q7 is null or q7 between 1 and 5),
  constraint usability_tests_q8_chk check (q8 is null or q8 between 1 and 5),
  constraint usability_tests_q9_chk check (q9 is null or q9 between 1 and 5),
  constraint usability_tests_q10_chk check (q10 is null or q10 between 1 and 5),
  constraint usability_tests_q11_chk check (q11 is null or q11 between 1 and 5),
  constraint usability_tests_q12_chk check (q12 is null or q12 between 1 and 5),
  constraint usability_tests_q13_chk check (q13 is null or q13 between 1 and 5),
  constraint usability_tests_q14_chk check (q14 is null or q14 between 1 and 5),
  constraint usability_tests_q15_chk check (q15 is null or q15 between 1 and 5),
  constraint usability_tests_q16_chk check (q16 is null or q16 between 1 and 5)
);

-- Existing tables created before q8-q16:
alter table public.usability_tests add column if not exists q8 smallint;
alter table public.usability_tests add column if not exists q9 smallint;
alter table public.usability_tests add column if not exists q10 smallint;
alter table public.usability_tests add column if not exists q11 smallint;
alter table public.usability_tests add column if not exists q12 smallint;
alter table public.usability_tests add column if not exists q13 smallint;
alter table public.usability_tests add column if not exists q14 smallint;
alter table public.usability_tests add column if not exists q15 smallint;
alter table public.usability_tests add column if not exists q16 smallint;

alter table public.usability_tests enable row level security;

revoke all on table public.usability_tests from anon, authenticated;
grant insert on table public.usability_tests to anon, authenticated;

drop policy if exists "usability_tests_insert" on public.usability_tests;
create policy "usability_tests_insert"
  on public.usability_tests
  for insert
  to anon, authenticated
  with check (true);
