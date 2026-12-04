-- claim_ai_review_job failed on every call ("column reference j.session_id is ambiguous": the table alias j clashed
-- with the record variable j), so the edge's AI review always got HTTP 500. Rename the alias.
do $migration$
declare
  d text := pg_get_functiondef('public.claim_ai_review_job(uuid)'::regprocedure);
  old_sql text := $a$update public.ai_review_jobs j set status='complete',completed_at=now(),updated_at=now()
    from public.class_sessions s where j.session_id=s.id and j.stage='live' and j.status='pending' and s.finalized_at is not null;$a$;
  new_sql text := $b$update public.ai_review_jobs aj set status='complete',completed_at=now(),updated_at=now()
    from public.class_sessions s where aj.session_id=s.id and aj.stage='live' and aj.status='pending' and s.finalized_at is not null;$b$;
begin
  if strpos(d, old_sql) = 0 then raise exception 'ai_claim_alias_fix: text not found'; end if;
  execute replace(d, old_sql, new_sql);
end
$migration$;
