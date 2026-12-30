-- 작업자 : 최현준
-- 작업일 : 2026-12-30
-- Admin-generated historical-reference estimates, including elapsed target hours.
begin;

create table public.yeouido_line5_estimates (
  target_at timestamptz primary key,
  station_line_id text not null default 'yeouido-5' check (station_line_id = 'yeouido-5') references public.station_lines(id),
  generated_at timestamptz not null,
  model_version text not null,
  reference_anchor timestamptz not null,
  reference_from date not null,
  reference_through date not null,
  boarding integer not null check (boarding >= 0),
  alighting integer not null check (alighting >= 0),
  weather_time timestamptz,
  temperature double precision,
  feels_like double precision,
  weather_source text,
  weather_fetched_at timestamptz,
  check (reference_from <= reference_through),
  check (reference_anchor <= target_at)
);

alter table public.yeouido_line5_estimates enable row level security;
revoke all on public.yeouido_line5_estimates from public, anon, authenticated;
grant select on public.yeouido_line5_estimates to anon, authenticated;
grant select, insert, update, delete on public.yeouido_line5_estimates to service_role;
create policy line5_estimates_read on public.yeouido_line5_estimates for select to anon, authenticated using (true);

commit;
