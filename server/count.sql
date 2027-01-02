-- あつ～るを開いた回数。モンスターヒーローの表・関数・ランキングとは関係がない。
-- 表は schema atsutool に置き、API には出さない。関数は atsutool-count（Edge Function）の service_role だけが呼べる。
-- 名前、手持ち、スクショ、端末の番号、IP は持たない。

create schema atsutool;
revoke all on schema atsutool from public;
comment on schema atsutool is 'あつ～る（aknkakykhk-maker/atsutool）専用。開いた回数だけ。モンスターヒーローとは別の物。';

-- 1日1行。日付は日本時間。minute と in_minute は、いたずらで数が跳ねるのを止めるための物。
create table atsutool.daily (
  day date primary key,
  opens integer not null default 0,
  people integer not null default 0,
  newcomers integer not null default 0,
  minute smallint not null default 0,
  in_minute integer not null default 0
) with (fillfactor = 50);

-- 数字を見てよい端末。鍵そのものは持たず、指紋（SHA-256）だけを持つ。
create table atsutool.viewers (
  token_hash text primary key check (token_hash ~ '^[0-9a-f]{64}$'),
  code text not null,
  asked_at timestamptz not null default now(),
  approved_at timestamptz
);
create unique index viewers_waiting_code on atsutool.viewers (code) where approved_at is null;

alter table atsutool.daily enable row level security;
alter table atsutool.viewers enable row level security;

-- 開いた時。1分に300回を超えた分は数えない。
create function public.atsutool_open(p_first_today boolean, p_first_ever boolean) returns void
language sql security definer set search_path = '' as $$
  insert into atsutool.daily as d (day, opens, people, newcomers, minute, in_minute)
  select (t at time zone 'Asia/Tokyo')::date, 1, coalesce(p_first_today, false)::int, coalesce(p_first_ever, false)::int,
         (extract(hour from t at time zone 'Asia/Tokyo') * 60 + extract(minute from t at time zone 'Asia/Tokyo'))::smallint, 1
  from (select pg_catalog.now() as t) n
  on conflict (day) do update set
    opens = d.opens + 1,
    people = d.people + excluded.people,
    newcomers = d.newcomers + excluded.newcomers,
    minute = excluded.minute,
    in_minute = case when d.minute = excluded.minute then d.in_minute + 1 else 1 end
  where d.minute <> excluded.minute or d.in_minute < 300
$$;

-- 認めた端末にだけ、数字を返す。それ以外は状態だけ。
create function public.atsutool_view(p_token_hash text) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare v atsutool.viewers; today date := (pg_catalog.now() at time zone 'Asia/Tokyo')::date;
begin
  select * into v from atsutool.viewers where token_hash = p_token_hash;
  if v.approved_at is null then
    if v.code is null or v.asked_at < pg_catalog.now() - interval '24 hours' then return jsonb_build_object('state', 'none'); end if;
    return jsonb_build_object('state', 'wait', 'code', v.code);
  end if;
  return (select jsonb_build_object('state', 'ok', 'day', today, 'since', min(day),
    'today', jsonb_build_array(coalesce(sum(opens) filter (where day = today), 0), coalesce(sum(people) filter (where day = today), 0)),
    'yesterday', jsonb_build_array(coalesce(sum(opens) filter (where day = today - 1), 0), coalesce(sum(people) filter (where day = today - 1), 0)),
    'total', jsonb_build_array(coalesce(sum(opens), 0), coalesce(sum(newcomers), 0))) from atsutool.daily);
end $$;

-- 見たい端末が番号をもらう。認めるのは管理する人だけ（SQL で approved_at を入れる）。番号は24時間で消える。
create function public.atsutool_ask(p_token_hash text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare c text;
begin
  if p_token_hash is null or p_token_hash !~ '^[0-9a-f]{64}$' then return jsonb_build_object('state', 'none'); end if;
  delete from atsutool.viewers where approved_at is null and asked_at < pg_catalog.now() - interval '24 hours';
  if not exists (select from atsutool.viewers where token_hash = p_token_hash) then
    if (select count(*) from atsutool.viewers where approved_at is null) >= 50 then return jsonb_build_object('state', 'full'); end if;
    loop
      c := lpad((floor(random() * 1000000))::int::text, 6, '0');
      exit when not exists (select from atsutool.viewers where code = c and approved_at is null);
    end loop;
    insert into atsutool.viewers (token_hash, code) values (p_token_hash, c) on conflict do nothing;
  end if;
  return public.atsutool_view(p_token_hash);
end $$;

revoke all on function public.atsutool_open(boolean, boolean), public.atsutool_view(text), public.atsutool_ask(text) from public, anon, authenticated;
grant execute on function public.atsutool_open(boolean, boolean), public.atsutool_view(text), public.atsutool_ask(text) to service_role;
comment on function public.atsutool_open(boolean, boolean) is 'あつ～る専用。開いた回数を足す。';
comment on function public.atsutool_view(text) is 'あつ～る専用。認めた端末にだけ回数を返す。';
comment on function public.atsutool_ask(text) is 'あつ～る専用。見たい端末に番号を出す。';
