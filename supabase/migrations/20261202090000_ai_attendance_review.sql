-- Local LLM review jobs and immutable findings. The model never has database credentials.
insert into public.settings (key, value)
values ('ai_review', '{"mode":"off","model":"qwen2.5:3b","live_checks":true,"auto_apply_min_confidence":0.98}'::jsonb)
on conflict (key) do nothing;

create table public.ai_review_jobs (
  id uuid primary key default gen_random_uuid(), session_id uuid not null references public.class_sessions on delete cascade,
  room_id uuid references public.rooms on delete set null, stage text not null check (stage in ('live','final')),
  status text not null default 'pending' check (status in ('pending','claimed','complete','failed')),
  model text not null, mode text not null check (mode in ('recommend','auto_apply')),
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  claimed_by uuid references public.edge_devices on delete set null, claimed_at timestamptz,
  completed_at timestamptz, error text, unique (session_id, stage)
);
alter table public.ai_review_jobs add column input_event_ids uuid[] not null default '{}';
create index ai_review_jobs_pending on public.ai_review_jobs (room_id, created_at) where status = 'pending';
alter table public.ai_review_jobs enable row level security;
create policy "ai_review_jobs: admin read" on public.ai_review_jobs for select to authenticated using (public.is_admin());

create table public.ai_review_findings (
  id uuid primary key default gen_random_uuid(), job_id uuid not null references public.ai_review_jobs on delete cascade,
  session_id uuid not null, student_id uuid not null, current_status public.att_status not null,
  proposed_status public.att_status not null check (proposed_status in ('present','late','absent')),
  confidence numeric not null check (confidence between 0 and 1),
  reason text not null check (length(reason) between 1 and 800), evidence_event_ids uuid[] not null default '{}',
  resolution text not null default 'pending' check (resolution in ('pending','applied','rejected','stale')),
  model text not null, prompt_version text not null default 'attendance-review-v1', created_at timestamptz not null default now(), resolved_at timestamptz,
  resolved_by uuid references public.profiles on delete set null,
  foreign key (session_id, student_id) references public.attendance on delete cascade
);
create index ai_review_findings_session on public.ai_review_findings (session_id, created_at desc);
alter table public.ai_review_findings enable row level security;
create policy "ai_review_findings: admin read" on public.ai_review_findings for select to authenticated using (public.is_admin());
create policy "ai_review_findings: admin resolve" on public.ai_review_findings for update to authenticated
  using (public.is_admin()) with check (public.is_admin());
grant select on public.ai_review_jobs, public.ai_review_findings to authenticated, service_role;
grant update (resolution,resolved_at,resolved_by) on public.ai_review_findings to authenticated;
grant all on public.ai_review_jobs, public.ai_review_findings to service_role;

alter table public.attendance_evidence drop constraint attendance_evidence_source_check;
alter table public.attendance_evidence add constraint attendance_evidence_source_check
  check (source in ('gate_event','verification_attempt','manual','appeal','engine','room_event','ai_review'));

create or replace function public.enqueue_ai_review(p_session uuid, p_stage text)
returns void language plpgsql security definer set search_path = '' as $$
declare cfg jsonb; s public.class_sessions%rowtype;
begin
  select value into cfg from public.settings where key = 'ai_review';
  if coalesce(cfg->>'mode','off') = 'off' then return; end if;
  if p_stage = 'live' and coalesce((cfg->>'live_checks')::boolean, true) is not true then return; end if;
  select * into s from public.class_sessions where id = p_session;
  if not found then return; end if;
  if p_stage = 'live' and s.finalized_at is not null then return; end if;
  insert into public.ai_review_jobs (session_id, room_id, stage, model, mode)
    values (p_session, s.room_id, p_stage, coalesce(cfg->>'model','qwen2.5:3b'), cfg->>'mode')
  on conflict (session_id, stage) do update set
    status = case when ai_review_jobs.status = 'claimed' then 'claimed' else 'pending' end,
    model = excluded.model, mode = excluded.mode, updated_at = now(), error = null;
end $$;
revoke all on function public.enqueue_ai_review(uuid,text) from public, anon, authenticated;
grant execute on function public.enqueue_ai_review(uuid,text) to service_role;

create or replace function public.enqueue_ai_live_review()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
  if new.session_id is not null and new.event_type in ('GATE_ENTRY_RECOGNISED','GATE_PERSON_OUT','ROOM_SEEN','OCCUPANCY_UPDATED') then
    if exists(select 1 from public.class_sessions where id=new.session_id and finalized_at is not null) then
      perform public.enqueue_ai_review(new.session_id, 'final');
    else
      perform public.enqueue_ai_review(new.session_id, 'live');
    end if;
  end if;
  return new;
end $$;
create trigger edge_events_enqueue_ai_review after insert on public.edge_events
for each row execute function public.enqueue_ai_live_review();

create or replace function public.enqueue_ai_verification_review()
returns trigger language plpgsql security definer set search_path = '' as $$
declare sid uuid; stage text;
begin
  select r.session_id into sid from public.verification_requests r where r.id=new.request_id;
  if sid is not null then
    select case when finalized_at is null then 'live' else 'final' end into stage from public.class_sessions where id=sid;
    perform public.enqueue_ai_review(sid,stage);
  end if;
  return new;
end $$;
create trigger verification_attempt_enqueue_ai_review after insert on public.verification_attempts
for each row execute function public.enqueue_ai_verification_review();

create or replace function public.enqueue_ai_final_review()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
  if old.finalized_at is null and new.finalized_at is not null then
    update public.ai_review_jobs set status='complete',completed_at=now(),updated_at=now()
      where session_id=new.id and stage='live' and status='pending';
    perform public.enqueue_ai_review(new.id, 'final');
  end if;
  return new;
end $$;
create trigger session_finalize_enqueue_ai_review after update of finalized_at on public.class_sessions
for each row execute function public.enqueue_ai_final_review();

create or replace function public.claim_ai_review_job(p_device uuid)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare j public.ai_review_jobs%rowtype; timeline jsonb; roster jsonb; cfg jsonb; event_ids uuid[];
begin
  select value into cfg from public.settings where key='ai_review';
  if coalesce(cfg->>'mode','off') = 'off' then return null; end if;
  update public.ai_review_jobs j set status='complete',completed_at=now(),updated_at=now()
    from public.class_sessions s where j.session_id=s.id and j.stage='live' and j.status='pending' and s.finalized_at is not null;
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
      model=coalesce(cfg->>'model',model),mode=cfg->>'mode',input_event_ids=event_ids,error=null
    where id=j.id returning * into j;
  select coalesce(jsonb_agg(jsonb_build_object('student_id',a.student_id,'status',a.status,'method',a.method,
    'first_seen_at',a.first_seen_at,'last_verified_at',a.last_verified_at,'flags',a.flags,'updated_at',a.updated_at)
    order by a.student_id),'[]'::jsonb) into roster from public.attendance a where a.session_id=j.session_id;
  return jsonb_build_object('id',j.id,'session_id',j.session_id,'stage',j.stage,'mode',j.mode,'model',j.model,
    'prompt_version','attendance-review-v1','input_event_ids',to_jsonb(j.input_event_ids),
    'events',timeline,'attendance',roster);
end $$;
revoke all on function public.claim_ai_review_job(uuid) from public, anon, authenticated;
grant execute on function public.claim_ai_review_job(uuid) to service_role;

create or replace function public.apply_ai_review_finding(p_finding uuid, p_auto boolean default false)
returns text language plpgsql security definer set search_path = '' as $$
declare f public.ai_review_findings%rowtype; a public.attendance%rowtype; s public.class_sessions%rowtype; min_conf numeric;
        trusted_at timestamptz; last_out timestamptz; last_out_id uuid; passed_first_mismatch boolean; expected public.att_status;
begin
  if coalesce(auth.role(),'') <> 'service_role' and not public.is_admin() then raise exception 'admin required' using errcode='42501'; end if;
  if p_auto and coalesce(auth.role(),'') <> 'service_role' then raise exception 'service role required for auto-apply' using errcode='42501'; end if;
  select * into f from public.ai_review_findings where id=p_finding for update;
  if not found or f.resolution <> 'pending' then return 'stale'; end if;
  select * into a from public.attendance where session_id=f.session_id and student_id=f.student_id for update;
  select * into s from public.class_sessions where id=f.session_id;
  select coalesce((value->>'auto_apply_min_confidence')::numeric,0.98) into min_conf from public.settings where key='ai_review';
  if p_auto then
    if a.flags && array['needs_review']::text[] then
      update public.ai_review_findings set resolution='stale',resolved_at=now() where id=f.id;
      return 'stale';
    end if;
    if f.proposed_status in ('present','late') then
      if f.current_status not in ('pending','absent') or a.flags && array['left_no_return']::text[] then
        update public.ai_review_findings set resolution='stale',resolved_at=now() where id=f.id;
        return 'stale';
      end if;
      select min(observed_at) into trusted_at from (
        select e.observed_at from public.edge_events e
          where e.session_id=f.session_id and e.event_type in ('GATE_ENTRY_RECOGNISED','ROOM_SEEN')
            and e.payload->>'student_id'=f.student_id::text
        union all
        select v.created_at from public.verification_attempts v
          join public.verification_requests r on r.id=v.request_id
          where r.session_id=f.session_id and v.student_id=f.student_id and v.result='pass' and r.kind<>'recheck'
      ) trusted;
      select exists(
        select 1 from public.verification_attempts v join public.verification_requests r on r.id=v.request_id
         where r.session_id=f.session_id and v.student_id=f.student_id and v.result='pass' and r.kind='mismatch'
           and r.id=(select first_req.id from public.verification_requests first_req
             where first_req.session_id=f.session_id and first_req.kind='mismatch' order by first_req.opens_at,first_req.id limit 1)
      ) into passed_first_mismatch;
      if trusted_at is null then
        update public.ai_review_findings set resolution='stale',resolved_at=now() where id=f.id;
        return 'stale';
      end if;
      expected := case
        when passed_first_mismatch then 'present'::public.att_status
        when trusted_at <= s.starts_at + make_interval(mins => coalesce((s.policy->>'present_until_min')::int,10)) then 'present'::public.att_status
        when trusted_at <= s.starts_at + make_interval(mins => coalesce((s.policy->>'late_until_min')::int,30)) then 'late'::public.att_status
        else 'absent'::public.att_status end;
      if expected <> f.proposed_status then
        update public.ai_review_findings set resolution='stale',resolved_at=now() where id=f.id;
        return 'stale';
      end if;
    elsif f.proposed_status = 'absent' and f.current_status in ('present','late') then
      if s.finalized_at is null or a.updated_by is not null then
        update public.ai_review_findings set resolution='stale',resolved_at=now() where id=f.id;
        return 'stale';
      end if;
      select e.event_id,e.observed_at into last_out_id,last_out from public.edge_events e
        where e.session_id=f.session_id and e.event_type='GATE_PERSON_OUT' and e.payload->>'student_id'=f.student_id::text
        order by e.observed_at desc,e.event_id desc limit 1;
      if last_out is null or not (last_out_id=any(f.evidence_event_ids)) or exists(
        select 1 from public.edge_events e where e.session_id=f.session_id and e.payload->>'student_id'=f.student_id::text
          and e.observed_at>last_out and e.event_type in ('GATE_ENTRY_RECOGNISED','ROOM_SEEN')
      ) or exists(
        select 1 from public.verification_attempts v join public.verification_requests r on r.id=v.request_id
          where r.session_id=f.session_id and v.student_id=f.student_id and v.result='pass' and v.created_at>last_out
      ) or exists(
        select 1 from public.attendance_evidence x where x.session_id=f.session_id and x.student_id=f.student_id
          and x.source in ('manual','appeal','verification_attempt') and x.created_at>last_out
      ) then
        update public.ai_review_findings set resolution='stale',resolved_at=now() where id=f.id;
        return 'stale';
      end if;
    else
      update public.ai_review_findings set resolution='stale',resolved_at=now() where id=f.id;
      return 'stale';
    end if;
  end if;
  if a.status <> f.current_status or s.locked_at is not null or a.method in ('manual','appeal')
     or a.status in ('excused','left_early') or (p_auto and f.confidence < min_conf) then
    update public.ai_review_findings set resolution='stale',resolved_at=now(),resolved_by=auth.uid() where id=f.id;
    return 'stale';
  end if;
  perform set_config('app.audit_reason', 'AI review '||f.id::text||' ('||f.model||'): '||f.reason, true);
  update public.attendance set status=f.proposed_status, method=null, updated_by=auth.uid(), updated_at=now(),
    flags=case when p_auto and f.proposed_status='absent' and not ('left_no_return'=any(flags)) then flags||'left_no_return'::text[] else flags end,
    note=left(concat_ws(E'\n',nullif(note,''),case when p_auto and f.proposed_status='absent' then 'left without a later return' end,'AI review: '||f.reason),1000)
    where session_id=f.session_id and student_id=f.student_id;
  insert into public.attendance_evidence(session_id,student_id,source,source_id,weight,rule_version,detail)
    values(f.session_id,f.student_id,'ai_review',f.id::text,'context',f.model,
      jsonb_build_object('confidence',f.confidence,'reason',f.reason,'evidence_event_ids',f.evidence_event_ids,'auto',p_auto));
  update public.ai_review_findings set resolution='applied',resolved_at=now(),resolved_by=auth.uid() where id=f.id;
  return 'applied';
end $$;
revoke all on function public.apply_ai_review_finding(uuid,boolean) from public, anon;
grant execute on function public.apply_ai_review_finding(uuid,boolean) to authenticated, service_role;
