-- 작업자 : 최현준
-- 작업일 : 2026-12-29
-- Public read-only projections. The owner intentionally reads across ticket
-- ownership boundaries. The original RLS policies and write grants stay intact.
begin;

create view public.public_inquiries with (security_barrier = true, security_invoker = false) as
select id, category, subject, message, status, reply, created_at
from public.inquiries;

create view public.public_in_progress_bugs with (security_barrier = true, security_invoker = false) as
select id, area, subject, description, status, reply, created_at
from public.bug_reports
where status = 'in_progress';

revoke all on public.public_inquiries, public.public_in_progress_bugs from public, anon, authenticated;
grant select on public.public_inquiries, public.public_in_progress_bugs to anon, authenticated;

commit;
