-- AI review provider: the local Ollama model (default) or an opencode model (user decision 2026-12-07).
-- opencode models other than its own ollama/* provider run in the cloud: the admin chooses that explicitly.
alter table public.ai_review_jobs add column if not exists provider text not null default 'ollama'
  check (provider in ('ollama', 'opencode'));

create or replace function public.claim_ai_review_job(p_device uuid)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare j public.ai_review_jobs%rowtype; timeline jsonb; roster jsonb; cfg jsonb; event_ids uuid[];
begin
  select value into cfg from public.settings where key='ai_review';
  if coalesce(cfg->>'mode','off') = 'off' then return null; end if;
  update public.ai_review_jobs aj set status='complete',completed_at=now(),updated_at=now()
    from public.class_sessions s where aj.session_id=s.id and aj.stage='live' and aj.status='pending' and s.finalized_at is not null;
  update public.ai_review_jobs set status='pending', claimed_by=null, claimed_at=null
    where status='claimed' and claimed_at < now() - interval '10 minutes';
  select * into j from public.ai_review_jobs
    where status='pending' and room_id=(select room_id from public.edge_devices where id=p_device and is_active)
    order by case stage when 'live' then 0 else 1 end, created_at
    limit 1 for update skip locked;
  if not found then return null; end if;
  with timeline_rows as (
    select e.event_id as ref,e.event_type as kind,e.observed_at as at,e.payload,e.payload->>'student_id' as student_id
      from public.edge_events e where e.session_id=j.session_id
    union all
    select v.id,'VERIFY_ATTEMPT_'||upper(v.result),v.created_at,
      jsonb_build_object('result',v.result,'face_score',v.face_score,'liveness_ok',v.liveness_ok,
        'gps_ok',v.gps_ok,'qr_ok',v.qr_ok),v.student_id::text
      from public.verification_attempts v join public.verification_requests r on r.id=v.request_id
      where r.session_id=j.session_id
  )
  select coalesce(array_agg(ref order by at,ref),'{}'::uuid[]),
    coalesce(jsonb_agg(jsonb_build_object('event_id',ref,'type',kind,'at',at,'student_id',student_id,'payload',payload)
      order by at,ref),'[]'::jsonb)
    into event_ids,timeline from timeline_rows;
  update public.ai_review_jobs set status='claimed', claimed_by=p_device, claimed_at=now(),
      model=coalesce(cfg->>'model',model),provider=coalesce(cfg->>'provider','ollama'),mode=cfg->>'mode',input_event_ids=event_ids,error=null
    where id=j.id returning * into j;
  select coalesce(jsonb_agg(jsonb_build_object('student_id',a.student_id,'status',a.status,'method',a.method,
    'first_seen_at',a.first_seen_at,'last_verified_at',a.last_verified_at,'flags',a.flags,'updated_at',a.updated_at)
    order by a.student_id),'[]'::jsonb) into roster from public.attendance a where a.session_id=j.session_id;
  return jsonb_build_object('id',j.id,'session_id',j.session_id,'stage',j.stage,'mode',j.mode,'model',j.model,'provider',j.provider,
    'prompt_version','attendance-review-v1','input_event_ids',to_jsonb(j.input_event_ids),
    'events',timeline,'attendance',roster);
end $$;
revoke all on function public.claim_ai_review_job(uuid) from public, anon, authenticated;
grant execute on function public.claim_ai_review_job(uuid) to service_role;
