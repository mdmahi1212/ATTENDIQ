begin;
create extension if not exists pgtap;
select plan(7);

select ok(to_regclass('public.ai_review_jobs') is not null, 'AI review job queue exists');
select ok(to_regclass('public.ai_review_findings') is not null, 'AI review findings exist');
select ok((select relrowsecurity from pg_class where oid='public.ai_review_jobs'::regclass), 'job queue has RLS');
select ok((select relrowsecurity from pg_class where oid='public.ai_review_findings'::regclass), 'findings have RLS');
select ok(not has_function_privilege('anon','public.claim_ai_review_job(uuid)','EXECUTE'), 'anonymous cannot claim AI work');
select ok(not has_function_privilege('anon','public.apply_ai_review_finding(uuid,boolean)','EXECUTE'), 'anonymous cannot apply AI findings');
select ok(
  position('last_out_id' in pg_get_functiondef('public.apply_ai_review_finding(uuid,boolean)'::regprocedure)) > 0
  and position('GATE_PERSON_OUT' in pg_get_functiondef('public.apply_ai_review_finding(uuid,boolean)'::regprocedure)) > 0
  and position('first_mismatch' in pg_get_functiondef('public.apply_ai_review_finding(uuid,boolean)'::regprocedure)) > 0,
  'automatic status changes are guarded by cited exit and trusted-arrival evidence'
);

select * from finish();
rollback;
