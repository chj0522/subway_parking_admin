-- 문의·신고는 작성자와 관리자만 조회합니다.
-- 기존 공개 목록 뷰가 적용된 환경에서는 이를 제거합니다.
-- 원본 테이블의 owner/admin RLS 정책은 변경하지 않습니다.
begin;
drop view if exists public.public_inquiries;
drop view if exists public.public_in_progress_bugs;
commit;
