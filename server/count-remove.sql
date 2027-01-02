-- 回数をためる箱を丸ごと消す。数も消える。Edge Function の atsutool-count は、Supabase の画面の Edge Functions から消す。
drop function if exists public.atsutool_open(boolean, boolean), public.atsutool_view(text), public.atsutool_ask(text);
drop schema if exists atsutool cascade;
