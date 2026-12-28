begin;

create schema subway_private;
revoke all on schema subway_private from public, anon, authenticated;
grant usage on schema subway_private to service_role;

create table public.station_lines (
  id text primary key,
  station_id text not null,
  station_name text not null,
  line_code text not null,
  station_code integer not null,
  unique (station_id, line_code),
  unique (station_code)
);
insert into public.station_lines values
 ('yeouido-5','yeouido','여의도역','5',2527),
 ('yeouido-9','yeouido','여의도역','9',4115),
 ('gangnam-sinbundang','gangnam','강남역','sinbundang',4307);

create table subway_private.source_ingestions (
  id uuid primary key default gen_random_uuid(),
  service_date date not null,
  source_name text not null,
  archive_sha256 text,
  available_at timestamptz,
  collected_at timestamptz not null default now(),
  status text not null check (status in ('success','partial','failed','not_listed')),
  missing_passenger_tables text[] not null default '{}',
  missing_reference_tables text[] not null default '{}',
  error_message text
);
create index on subway_private.source_ingestions (service_date, collected_at desc);

create table subway_private.station_observations (
  station_line_id text not null references public.station_lines(id),
  target_at timestamptz not null,
  ingestion_id uuid not null references subway_private.source_ingestions(id),
  boarding integer check (boarding >= 0),
  alighting integer check (alighting >= 0),
  known_at timestamptz not null,
  primary key (station_line_id,target_at,ingestion_id),
  check (boarding is not null or alighting is not null)
);
create index on subway_private.station_observations (station_line_id,target_at,known_at desc);

create table public.station_actual (
  station_line_id text not null references public.station_lines(id),
  target_at timestamptz not null,
  boarding integer check (boarding >= 0),
  alighting integer check (alighting >= 0),
  collected_at timestamptz not null,
  known_at timestamptz not null,
  ingestion_id uuid not null references subway_private.source_ingestions(id),
  quality text not null check (quality in ('complete','passenger_partial','unknown')),
  primary key (station_line_id,target_at),
  check (boarding is not null or alighting is not null)
);

create table subway_private.model_versions (
  model_version text primary key,
  model_key text not null check (model_key in ('basic','plus')),
  created_at timestamptz not null default now(),
  artifact_uri text not null,
  artifact_sha256 text,
  feature_schema jsonb not null default '{}',
  rules jsonb not null default '{}'
);

create table subway_private.forecast_runs (
  id uuid primary key default gen_random_uuid(),
  run_key text not null unique,
  model_version text not null references subway_private.model_versions(model_version),
  run_kind text not null check (run_kind in ('live','backtest')),
  forecast_origin_at timestamptz not null,
  generated_at timestamptz not null default now(),
  history_cutoff_at timestamptz not null,
  target_from timestamptz not null,
  target_until timestamptz not null,
  status text not null default 'running' check (status in ('running','ready','failed')),
  input_manifest jsonb not null default '{}',
  unique (id, model_version, generated_at),
  check (history_cutoff_at <= forecast_origin_at),
  check (target_from < target_until)
);

create table public.station_prediction (
  run_id uuid not null,
  model_version text not null,
  generated_at timestamptz not null,
  station_line_id text not null references public.station_lines(id),
  target_at timestamptz not null,
  boarding double precision check (boarding >= 0 and boarding < 'Infinity'::double precision),
  alighting double precision check (alighting >= 0 and alighting < 'Infinity'::double precision),
  primary key (run_id, station_line_id, target_at),
  foreign key (run_id, model_version, generated_at)
    references subway_private.forecast_runs(id, model_version, generated_at),
  check (boarding is not null or alighting is not null)
);
create index on public.station_prediction (station_line_id,target_at,generated_at desc);

create table public.station_publication (
  station_line_id text not null,
  target_at timestamptz not null,
  run_id uuid not null,
  published_at timestamptz not null default now(),
  primary key (station_line_id,target_at),
  foreign key (run_id,station_line_id,target_at)
    references public.station_prediction(run_id,station_line_id,target_at)
);

create table subway_private.forecast_evaluations (
  id uuid primary key default gen_random_uuid(),
  model_version text not null references subway_private.model_versions(model_version),
  station_line_id text not null references public.station_lines(id),
  evaluated_at timestamptz not null default now(),
  period_from date not null,
  period_until date not null,
  direction text not null check (direction in ('boarding','alighting','both')),
  hour smallint check (hour between 0 and 23),
  day_group text,
  observation_count integer not null check (observation_count >= 0),
  mape double precision,
  mae double precision,
  r2 double precision,
  over_10_count integer check (over_10_count between 0 and observation_count),
  evaluation_spec jsonb not null,
  evidence_uri text,
  check (period_from <= period_until)
);

create table subway_private.scheduled_events (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  starts_at timestamptz not null,
  ends_at timestamptz,
  known_at timestamptz not null,
  source_url text not null,
  supersedes_id uuid references subway_private.scheduled_events(id),
  check (ends_at is null or ends_at >= starts_at)
);
create table subway_private.event_station_distances (
  event_id uuid references subway_private.scheduled_events(id),
  station_line_id text references public.station_lines(id),
  distance_km numeric not null check (distance_km >= 0),
  primary key(event_id,station_line_id)
);

grant select, insert, update, delete on all tables in schema subway_private to service_role;

create table public.parking_actual (
  parking_id text not null check (parking_id in ('parking-1', 'parking-3')),
  target_at timestamptz not null,
  capacity integer not null check (capacity > 0),
  available integer not null check (available between 0 and capacity),
  collected_at timestamptz not null default now(),
  primary key (parking_id, target_at)
);

create table public.parking_prediction (
  parking_id text not null check (parking_id in ('parking-1', 'parking-3')),
  target_at timestamptz not null,
  generated_at timestamptz not null,
  capacity integer not null check (capacity > 0),
  available integer not null check (available between 0 and capacity),
  model_version text not null,
  primary key (parking_id, target_at, generated_at)
);

create table public.inquiries (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null default auth.uid() references auth.users(id),
  category text not null,
  subject text not null check (char_length(trim(subject)) between 1 and 100),
  message text not null check (char_length(trim(message)) between 1 and 2000),
  reply_email text not null check (char_length(reply_email) between 3 and 254),
  status text not null default 'received'
    check (status in ('received', 'in_progress', 'resolved')),
  reply text,
  created_at timestamptz not null default now(),
  processed_at timestamptz
);

create table public.bug_reports (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null default auth.uid() references auth.users(id),
  area text not null,
  subject text not null check (char_length(trim(subject)) between 1 and 100),
  description text not null check (char_length(trim(description)) between 1 and 2000),
  steps text check (char_length(steps) <= 2000),
  environment text check (char_length(environment) <= 200),
  reply_email text not null check (char_length(reply_email) between 3 and 254),
  status text not null default 'received'
    check (status in ('received', 'in_progress', 'resolved')),
  reply text,
  created_at timestamptz not null default now(),
  processed_at timestamptz
);

create table public.notices (
  id uuid primary key default gen_random_uuid(),
  category text not null,
  title text not null check (char_length(trim(title)) between 1 and 100),
  content text not null check (char_length(trim(content)) between 1 and 5000),
  author_id uuid not null default auth.uid() references auth.users(id),
  published boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index inquiries_user_created_idx
  on public.inquiries (user_id, created_at desc);
create index inquiries_status_created_idx
  on public.inquiries (status, created_at desc);
create index bugs_user_created_idx
  on public.bug_reports (user_id, created_at desc);
create index bugs_status_created_idx
  on public.bug_reports (status, created_at desc);
create index notices_published_created_idx
  on public.notices (created_at desc) where published;

do $$
declare
  t text;
begin
  foreach t in array array[
    'parking_actual', 'parking_prediction',
    'inquiries', 'bug_reports', 'notices'
  ]
  loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from public, anon, authenticated', t);
    execute format('grant all on public.%I to service_role', t);
  end loop;
end $$;

do $$
declare
  t text;
begin
  foreach t in array array[
    'parking_actual', 'parking_prediction'
  ]
  loop
    execute format('grant select on public.%I to anon, authenticated', t);
    execute format(
      'create policy "public read" on public.%I
       for select to anon, authenticated using (true)', t);
  end loop;
end $$;

grant select on public.inquiries, public.bug_reports to authenticated;

grant insert (user_id, category, subject, message, reply_email)
  on public.inquiries to authenticated;
grant insert (user_id, area, subject, description, steps, environment, reply_email)
  on public.bug_reports to authenticated;

grant update (status, reply, processed_at)
  on public.inquiries, public.bug_reports to authenticated;

do $$
declare
  t text;
begin
  foreach t in array array['inquiries', 'bug_reports']
  loop
    execute format(
      'create policy "owner or admin read" on public.%I
       for select to authenticated
       using (user_id = (select auth.uid())
         or (select auth.jwt()->''app_metadata''->>''role'') = ''admin'')', t);

    execute format(
      'create policy "owner insert" on public.%I
       for insert to authenticated
       with check (user_id = (select auth.uid())
         and status = ''received'' and reply is null
         and processed_at is null)', t);

    execute format(
      'create policy "admin update" on public.%I
       for update to authenticated
       using ((select auth.jwt()->''app_metadata''->>''role'') = ''admin'')
       with check ((select auth.jwt()->''app_metadata''->>''role'') = ''admin'')', t);
  end loop;
end $$;

grant select on public.notices to anon, authenticated;
grant insert (category, title, content, author_id, published)
  on public.notices to authenticated;
grant update (category, title, content, published, updated_at)
  on public.notices to authenticated;
grant delete on public.notices to authenticated;

create policy "published notice read" on public.notices
  for select to anon, authenticated using (published);

create policy "admin notice read" on public.notices
  for select to authenticated
  using ((select auth.jwt()->'app_metadata'->>'role') = 'admin');

create policy "admin notice insert" on public.notices
  for insert to authenticated
  with check (
    author_id = (select auth.uid())
    and (select auth.jwt()->'app_metadata'->>'role') = 'admin'
  );

create policy "admin notice update" on public.notices
  for update to authenticated
  using ((select auth.jwt()->'app_metadata'->>'role') = 'admin')
  with check ((select auth.jwt()->'app_metadata'->>'role') = 'admin');

create policy "admin notice delete" on public.notices
  for delete to authenticated
  using ((select auth.jwt()->'app_metadata'->>'role') = 'admin');


create function subway_private.check_station_publication() returns trigger
language plpgsql set search_path = '' as $$
begin
  if not exists (
    select 1 from subway_private.forecast_runs r
    where r.id = new.run_id and r.run_kind = 'live' and r.status = 'ready'
      and r.generated_at <= new.target_at and r.forecast_origin_at <= new.target_at
      and new.target_at >= r.target_from and new.target_at < r.target_until
  ) then
    raise exception 'Only ready live forecasts generated by target time can be published';
  end if;
  return new;
end;
$$;
revoke all on function subway_private.check_station_publication() from public, anon, authenticated;
grant execute on function subway_private.check_station_publication() to service_role;
create trigger check_station_publication before insert or update
on public.station_publication for each row execute function subway_private.check_station_publication();


do $$
declare t text;
begin
  foreach t in array array['station_lines','station_actual','station_prediction','station_publication']
  loop
    execute format('alter table public.%I enable row level security',t);
    execute format('revoke all on public.%I from public, anon, authenticated',t);
    execute format('grant select on public.%I to anon, authenticated',t);
    execute format('grant select, insert, update, delete on public.%I to service_role',t);
  end loop;
end $$;
create policy station_lines_read on public.station_lines for select to anon,authenticated using (true);
create policy station_actual_read on public.station_actual for select to anon,authenticated using (true);
create policy station_publication_read on public.station_publication for select to anon,authenticated using (true);
create policy station_prediction_read on public.station_prediction for select to anon,authenticated using (
  exists (select 1 from public.station_publication published
    where published.run_id=station_prediction.run_id
      and published.station_line_id=station_prediction.station_line_id
      and published.target_at=station_prediction.target_at)
);

create view public.station_latest_prediction with (security_invoker=true) as
select s.station_id, s.line_code, s.station_code, p.station_line_id,
       p.target_at, p.generated_at, p.model_version, p.boarding, p.alighting
from public.station_publication pub
join public.station_prediction p using (run_id, station_line_id, target_at)
join public.station_lines s on s.id=p.station_line_id;
revoke all on public.station_latest_prediction from public, anon, authenticated;
grant select on public.station_latest_prediction to anon, authenticated, service_role;

commit;
