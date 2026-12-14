-- Swarmdle leaderboards: run once in Supabase → SQL Editor → New query → Run.
-- Players never sign in: each browser gets a random id and posts under a nickname.

create table public.scores (
  id bigint generated always as identity primary key,
  player text not null check (char_length(player) between 8 and 64),
  name text not null check (name ~ '^[A-Za-z0-9 _-]{2,16}$'),
  mode text not null check (mode in ('easy', 'medium', 'hard', 'unl')),
  day date,
  guesses int not null check (guesses between 1 and 7),
  won boolean not null,
  hints int not null default 0 check (hints between 0 and 3),
  created_at timestamptz not null default now(),
  check ((mode = 'unl') = (day is null)),
  check (won = (guesses <= 6))
);

-- one score per player per daily puzzle
create unique index scores_daily_once on public.scores (player, mode, day) where day is not null;
create index scores_daily_lookup on public.scores (mode, day);

alter table public.scores enable row level security;
create policy "anyone can read scores" on public.scores for select to anon using (true);
create policy "anyone can add a score" on public.scores for insert to anon
  with check (day is null or day between current_date - 1 and current_date + 1);
grant select, insert on public.scores to anon;

-- lifetime unlimited stats per player
create view public.unl_stats with (security_invoker = on) as
select player,
       (array_agg(name order by created_at desc))[1] as name,
       count(*)::int as played,
       (count(*) filter (where won))::int as wins,
       round(100.0 * count(*) filter (where won) / count(*))::int as win_rate,
       round(avg(guesses) filter (where won), 2) as avg_guesses
from public.scores
where mode = 'unl'
group by player;
grant select on public.unl_stats to anon;
