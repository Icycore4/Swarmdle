-- Bee Swarmdle: one name per player, shown on every score. Run once in Supabase → SQL Editor → Run.

-- 1. players table: public id + name; a private secret proves which browser owns the name
create table public.players (
  id text primary key check (char_length(id) between 8 and 64),
  secret text,
  name text not null check (name ~ '^[A-Za-z0-9 _-]{2,16}$'),
  updated_at timestamptz not null default now()
);
insert into public.players (id, name)
select distinct on (player) player, name from public.scores order by player, created_at desc;

alter table public.players enable row level security;
revoke all on public.players from anon, authenticated;
grant select (id, name) on public.players to anon, authenticated;
create policy "anyone can read names" on public.players for select using (true);

-- 2. scores now point at a player instead of storing a copy of the name
drop view if exists public.unl_stats;
alter table public.scores drop column name;
alter table public.scores add constraint scores_player_fk foreign key (player) references public.players (id);
drop policy if exists "anyone can add a score" on public.scores;
revoke insert, update, delete on public.scores from anon, authenticated;

-- 3. the only ways to write: set your name, post your score
create function public.set_name(p_id text, p_secret text, p_name text) returns void
language plpgsql security definer set search_path = public as $$
begin
  if p_secret is null or char_length(p_secret) < 16 then raise exception 'bad secret'; end if;
  insert into players (id, secret, name) values (p_id, p_secret, p_name)
  on conflict (id) do update set name = excluded.name, secret = coalesce(players.secret, excluded.secret), updated_at = now()
    where players.secret is null or players.secret = excluded.secret;
  if not found then raise exception 'not your player'; end if;
end $$;

create function public.post_score(p_id text, p_secret text, p_mode text, p_day date, p_guesses int, p_won boolean, p_hints int) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not exists (select 1 from players where id = p_id and secret = p_secret) then raise exception 'unknown player'; end if;
  if p_day is not null and p_day not between current_date - 1 and current_date + 1 then raise exception 'bad day'; end if;
  insert into scores (player, mode, day, guesses, won, hints) values (p_id, p_mode, p_day, p_guesses, p_won, p_hints)
  on conflict do nothing;
end $$;

revoke execute on function public.set_name(text, text, text) from public;
revoke execute on function public.post_score(text, text, text, date, int, boolean, int) from public;
grant execute on function public.set_name(text, text, text) to anon, authenticated;
grant execute on function public.post_score(text, text, text, date, int, boolean, int) to anon, authenticated;

-- 4. what the leaderboards read, always with the current name
create view public.daily_scores with (security_invoker = on) as
select s.player, p.name, s.mode, s.day, s.guesses, s.won, s.hints, s.created_at
from public.scores s join public.players p on p.id = s.player
where s.day is not null;

create view public.unl_stats with (security_invoker = on) as
select s.player, p.name,
       count(*)::int as played,
       (count(*) filter (where s.won))::int as wins,
       round(100.0 * count(*) filter (where s.won) / count(*))::int as win_rate,
       round(avg(s.guesses) filter (where s.won), 2) as avg_guesses
from public.scores s join public.players p on p.id = s.player
where s.mode = 'unl'
group by s.player, p.name;

grant select on public.daily_scores, public.unl_stats to anon, authenticated;
