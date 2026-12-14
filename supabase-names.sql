-- Bee Swarmdle: player names, bee icons and levels. Run once in Supabase → SQL Editor → Run.

-- 1. players: public id, name and icon; a private secret proves which browser owns the account
create table public.players (
  id text primary key check (char_length(id) between 8 and 64),
  secret text,
  name text not null check (name ~ '^[A-Za-z0-9 _-]{2,16}$'),
  icon text not null default 'Basic',
  updated_at timestamptz not null default now()
);
insert into public.players (id, name)
select distinct on (player) player, name from public.scores order by player, created_at desc;

alter table public.players enable row level security;
revoke all on public.players from anon, authenticated;
grant select (id, name, icon) on public.players to anon, authenticated;
create policy "anyone can read players" on public.players for select using (true);

-- bees and the level each one unlocks at (Common 1, Rare 5, Epic 10, Legendary 15, Mythic 20, Event 25)
create table public.bees (name text primary key, min_level int not null);
insert into public.bees (name, min_level) values ('Baby',15), ('Basic',1), ('Bear',25), ('Bomber',5), ('Brave',5), ('Bubble',10), ('Bucko',10), ('Bumble',5), ('Buoyant',20), ('Carpenter',15), ('Cobalt',25), ('Commander',10), ('Cool',5), ('Crimson',25), ('Demo',10), ('Demon',15), ('Diamond',15), ('Digital',25), ('Exhausted',10), ('Festive',25), ('Fire',10), ('Frosty',10), ('Fuzzy',20), ('Gummy',25), ('Hasty',5), ('Honey',10), ('Lion',15), ('Looker',5), ('Music',15), ('Ninja',15), ('Photon',25), ('Precise',20), ('Puppy',25), ('Rad',5), ('Rage',10), ('Rascal',5), ('Riley',10), ('Shocked',10), ('Shy',15), ('Spicy',20), ('Stubborn',5), ('Tabby',25), ('Tadpole',20), ('Vector',20), ('Vicious',25), ('Windy',25);
alter table public.bees enable row level security;
create policy "anyone can read bees" on public.bees for select using (true);
grant select on public.bees to anon, authenticated;
alter table public.players add constraint players_icon_fk foreign key (icon) references public.bees (name);

-- 2. scores point at a player (no copied name) and remember how many combos the puzzle had
drop view if exists public.unl_stats;
alter table public.scores drop column name;
alter table public.scores add column combos int not null default 1 check (combos between 1 and 3);
update public.scores set combos = case mode when 'medium' then 2 when 'hard' then 3 else 1 end;
alter table public.scores add constraint scores_player_fk foreign key (player) references public.players (id);
drop policy if exists "anyone can add a score" on public.scores;
revoke insert, update, delete on public.scores from anon, authenticated;

-- 3. levels: XP from every finished game, any mode
--    10 for finishing, +20 for solving, +5 for each try under 7; x1 / x1.5 / x2 for 1 / 2 / 3 combos
--    every 100 XP is a level
create view public.player_levels with (security_invoker = on) as
select p.id as player,
       coalesce(sum(round((10 + case when s.won then 20 + (7 - s.guesses) * 5 else 0 end) * (1 + 0.5 * (s.combos - 1)))), 0)::int as xp,
       (coalesce(sum(round((10 + case when s.won then 20 + (7 - s.guesses) * 5 else 0 end) * (1 + 0.5 * (s.combos - 1)))), 0)::int / 100 + 1) as level
from public.players p left join public.scores s on s.player = p.id
group by p.id;

-- 4. the only ways to write: set name, set icon, post a score
create function public.set_name(p_id text, p_secret text, p_name text) returns void
language plpgsql security definer set search_path = public as $$
begin
  if p_secret is null or char_length(p_secret) < 16 then raise exception 'bad secret'; end if;
  insert into players (id, secret, name) values (p_id, p_secret, p_name)
  on conflict (id) do update set name = excluded.name, secret = coalesce(players.secret, excluded.secret), updated_at = now()
    where players.secret is null or players.secret = excluded.secret;
  if not found then raise exception 'not your player'; end if;
end $$;

create function public.set_icon(p_id text, p_secret text, p_icon text) returns void
language plpgsql security definer set search_path = public as $$
declare lv int; need int;
begin
  if not exists (select 1 from players where id = p_id and secret = p_secret) then raise exception 'unknown player'; end if;
  select min_level into need from bees where name = p_icon;
  if need is null then raise exception 'unknown bee'; end if;
  select level into lv from player_levels where player = p_id;
  if coalesce(lv, 1) < need then raise exception 'bee locked'; end if;
  update players set icon = p_icon, updated_at = now() where id = p_id;
end $$;

create function public.post_score(p_id text, p_secret text, p_mode text, p_day date, p_guesses int, p_won boolean, p_hints int, p_combos int) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not exists (select 1 from players where id = p_id and secret = p_secret) then raise exception 'unknown player'; end if;
  if p_day is not null and p_day not between current_date - 1 and current_date + 1 then raise exception 'bad day'; end if;
  insert into scores (player, mode, day, guesses, won, hints, combos) values (p_id, p_mode, p_day, p_guesses, p_won, p_hints, p_combos)
  on conflict do nothing;
end $$;

revoke execute on function public.set_name(text, text, text) from public;
revoke execute on function public.set_icon(text, text, text) from public;
revoke execute on function public.post_score(text, text, text, date, int, boolean, int, int) from public;
grant execute on function public.set_name(text, text, text) to anon, authenticated;
grant execute on function public.set_icon(text, text, text) to anon, authenticated;
grant execute on function public.post_score(text, text, text, date, int, boolean, int, int) to anon, authenticated;

-- 5. what the game reads, always with the current name, icon and level
create view public.player_cards with (security_invoker = on) as
select p.id as player, p.name, p.icon, l.xp, l.level
from public.players p join public.player_levels l on l.player = p.id;

create view public.daily_scores with (security_invoker = on) as
select s.player, c.name, c.icon, c.level, s.mode, s.day, s.guesses, s.won, s.hints, s.created_at
from public.scores s join public.player_cards c on c.player = s.player
where s.day is not null;

create view public.unl_stats with (security_invoker = on) as
select s.player, c.name, c.icon, c.level,
       count(*)::int as played,
       (count(*) filter (where s.won))::int as wins,
       round(100.0 * count(*) filter (where s.won) / count(*))::int as win_rate,
       round(avg(s.guesses) filter (where s.won), 2) as avg_guesses
from public.scores s join public.player_cards c on c.player = s.player
where s.mode = 'unl'
group by s.player, c.name, c.icon, c.level;

grant select on public.player_levels, public.player_cards, public.daily_scores, public.unl_stats to anon, authenticated;
