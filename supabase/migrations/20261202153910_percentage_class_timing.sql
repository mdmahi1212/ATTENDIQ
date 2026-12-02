-- Store attendance checkpoints as a share of class duration. Existing 90-minute defaults remain equivalent.
create or replace function public.class_seconds_for_percent(p_duration interval, p_percent numeric)
returns int
language sql immutable set search_path = '' as $$
  select greatest(0, round(extract(epoch from p_duration) * least(100, greatest(0, p_percent)) / 100)::int)
$$;

create or replace function public.class_minutes_for_percent(p_duration interval, p_percent numeric)
returns int
language sql immutable set search_path = '' as $$
  select case when p_percent <= 0 then 0 else greatest(1, round(extract(epoch from p_duration) * least(100, greatest(0, p_percent)) / 6000)::int) end
$$;

create or replace function public.materialize_class_timing_percentages()
returns trigger
language plpgsql set search_path = '' as $$
declare
  duration interval := new.ends_at - new.starts_at;
  timing record;
  percent_value numeric;
begin
  if new.policy is null or duration <= interval '0 seconds' then return new; end if;
  for timing in
    select * from (values
      ('present_until_pct', 'present_until_min', 'present_until_seconds'),
      ('late_until_pct', 'late_until_min', 'late_until_seconds'),
      ('first_mismatch_check_pct', 'first_mismatch_check_min', 'first_mismatch_check_seconds'),
      ('mismatch_interval_pct', 'mismatch_interval_min', 'mismatch_interval_seconds'),
      ('verify_window_pct', 'verify_window_min', 'verify_window_seconds'),
      ('recheck_before_end_pct', 'recheck_before_end_min', 'recheck_before_end_seconds'),
      ('recheck_window_pct', 'recheck_window_min', 'recheck_window_seconds')
    ) as t(percent_key, minutes_key, seconds_key)
  loop
    if new.policy ? timing.percent_key then
      percent_value := (new.policy->>timing.percent_key)::numeric;
      new.policy := jsonb_set(new.policy, array[timing.seconds_key],
        to_jsonb(public.class_seconds_for_percent(duration, percent_value)), true);
      new.policy := jsonb_set(new.policy, array[timing.minutes_key],
        to_jsonb(public.class_minutes_for_percent(duration, percent_value)), true);
    end if;
  end loop;
  return new;
end $$;

drop trigger if exists class_sessions_materialize_timing on public.class_sessions;
create trigger class_sessions_materialize_timing
before insert or update of starts_at, ends_at, policy on public.class_sessions
for each row execute function public.materialize_class_timing_percentages();

-- Convert existing minute settings using a 90-minute reference, without losing the old values.
update public.settings
set value = value || jsonb_build_object(
  'present_until_pct', coalesce((value->>'present_until_pct')::numeric, round(coalesce((value->>'present_until_min')::numeric, 10) / 90 * 100, 2)),
  'late_until_pct', coalesce((value->>'late_until_pct')::numeric, round(coalesce((value->>'late_until_min')::numeric, 30) / 90 * 100, 2)),
  'first_mismatch_check_pct', coalesce((value->>'first_mismatch_check_pct')::numeric, round(coalesce((value->>'first_mismatch_check_min')::numeric, 10) / 90 * 100, 2)),
  'mismatch_interval_pct', coalesce((value->>'mismatch_interval_pct')::numeric, round(coalesce((value->>'mismatch_interval_min')::numeric, 5) / 90 * 100, 2)),
  'verify_window_pct', coalesce((value->>'verify_window_pct')::numeric, round(coalesce((value->>'verify_window_min')::numeric, 5) / 90 * 100, 2)),
  'recheck_before_end_pct', coalesce((value->>'recheck_before_end_pct')::numeric, round(coalesce((value->>'recheck_before_end_min')::numeric, 5) / 90 * 100, 2)),
  'recheck_window_pct', coalesce((value->>'recheck_window_pct')::numeric, round(coalesce((value->>'recheck_window_min')::numeric, 4) / 90 * 100, 2))
)
where key = 'policy';

create or replace function public.status_for_time(p_session uuid, p_at timestamptz)
returns public.att_status
language sql stable set search_path = '' as $$
  select case
    when p_at <= s.starts_at + make_interval(secs => coalesce(
      (s.policy->>'present_until_seconds')::int,
      public.pol_int(s.policy, 'present_until_min', 10) * 60)) then 'present'::public.att_status
    when p_at <= s.starts_at + make_interval(secs => coalesce(
      (s.policy->>'late_until_seconds')::int,
      public.pol_int(s.policy, 'late_until_min', 30) * 60)) then 'late'::public.att_status
    else 'absent'::public.att_status
  end
  from public.class_sessions s where s.id = p_session
$$;

-- Run count checks on each stable occupancy update as well as on the one-minute safety tick.
-- Short demos (for example a 6-minute video) must not wait for the next minute to notice an exit.
create or replace function public.check_counts_on_stable_occupancy()
returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if new.stable then perform public.run_count_checks(new.session_id, new.ts); end if;
  return new;
end $$;

revoke all on function public.check_counts_on_stable_occupancy() from public, anon, authenticated;
drop trigger if exists occupancy_samples_check_attendance on public.occupancy_samples;
create trigger occupancy_samples_check_attendance
after insert on public.occupancy_samples
for each row execute function public.check_counts_on_stable_occupancy();

-- Do not permanently consume the one final-count check when the count still matches: a student may leave later.
create or replace function public.run_count_checks(p_session uuid, p_now timestamptz default now())
returns void
language plpgsql security definer set search_path = '' as $$
declare
  s public.class_sessions;
  v_c int;
  v_v int;
  v_enr int;
  v_tol int;
  v_int interval;
begin
  select * into s from public.class_sessions where id = p_session for update;
  if s.state not in ('live','recheck') or p_now >= s.ends_at then return; end if;
  select greatest(o.smoothed - s.staff_count, 0) into v_c
    from public.occupancy_samples o
   where o.session_id = p_session and o.stable and o.ts >= p_now - interval '2 minutes' and o.ts <= p_now
   order by o.ts desc limit 1;
  select count(*) filter (where status in ('present','late')), count(*)
    into v_v, v_enr from public.attendance where session_id = p_session;
  v_tol := public.pol_int(s.policy, 'count_tolerance', 1);
  v_int := make_interval(mins => public.pol_int(s.policy, 'mismatch_interval_min', 5));

  if p_now >= s.ends_at - make_interval(mins => public.pol_int(s.policy, 'recheck_before_end_min', 5)) then
    if s.recheck_checked_at is null and v_c is not null and v_c < v_v - v_tol then
      update public.class_sessions set recheck_checked_at = p_now where id = p_session;
      perform public.notify_session_staff(p_session, 'count_alert', 'Count does not match',
        format('Verified %s, counted %s - review the count and start a recheck if needed.', v_v, v_c),
        jsonb_build_object('verified', v_v, 'counted', v_c));
    end if;
    return;
  end if;

  if v_c is null
     or p_now < s.starts_at + make_interval(mins => public.pol_int(s.policy, 'first_mismatch_check_min', 10))
     or (s.last_mismatch_check_at is not null and p_now < s.last_mismatch_check_at + v_int) then
    return;
  end if;
  update public.class_sessions set last_mismatch_check_at = p_now where id = p_session;
  if v_c > v_enr and s.over_enrolled_alerted_at is null then
    update public.class_sessions set over_enrolled_alerted_at = p_now where id = p_session;
    perform public.notify_session_staff(p_session, 'count_alert', 'More people than enrolled',
      format('Counted %s, enrolled %s. Nobody was marked.', v_c, v_enr),
      jsonb_build_object('counted', v_c, 'enrolled', v_enr));
  end if;
  if v_c > v_v and exists (select 1 from public.attendance where session_id = p_session and status = 'pending') then
    perform public.open_verification_request(p_session, 'mismatch', null, p_now);
  end if;
  if v_c < v_v then
    if s.low_count_since is null then
      update public.class_sessions set low_count_since = p_now where id = p_session;
    elsif p_now >= s.low_count_since + v_int and s.low_count_alerted_at is null then
      update public.class_sessions set low_count_alerted_at = p_now where id = p_session;
      perform public.notify_session_staff(p_session, 'count_alert', 'Fewer people than verified',
        format('%s fewer people than verified.', v_v - v_c),
        jsonb_build_object('verified', v_v, 'counted', v_c));
    end if;
  else
    update public.class_sessions set low_count_since = null, low_count_alerted_at = null
     where id = p_session and low_count_since is not null;
  end if;
end $$;

-- Keep AI auto-apply aligned with the same precise event-time status rule.
create or replace function public.apply_ai_review_finding(p_finding uuid, p_auto boolean default false)
returns text language plpgsql security definer set search_path = '' as $$
declare
  f public.ai_review_findings%rowtype;
  a public.attendance%rowtype;
  s public.class_sessions%rowtype;
  min_conf numeric;
  trusted_at timestamptz;
  last_out timestamptz;
  last_out_id uuid;
  passed_first_mismatch boolean;
  expected public.att_status;
begin
  if coalesce(auth.role(),'') <> 'service_role' and not public.is_admin() then
    raise exception 'admin required' using errcode='42501';
  end if;
  if p_auto and coalesce(auth.role(),'') <> 'service_role' then
    raise exception 'service role required for auto-apply' using errcode='42501';
  end if;
  select * into f from public.ai_review_findings where id=p_finding for update;
  if not found or f.resolution <> 'pending' then return 'stale'; end if;
  select * into a from public.attendance where session_id=f.session_id and student_id=f.student_id for update;
  select * into s from public.class_sessions where id=f.session_id;
  select coalesce((value->>'auto_apply_min_confidence')::numeric,0.98)
    into min_conf from public.settings where key='ai_review';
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
             where first_req.session_id=f.session_id and first_req.kind='mismatch'
             order by first_req.opens_at,first_req.id limit 1)
      ) into passed_first_mismatch;
      if trusted_at is null then
        update public.ai_review_findings set resolution='stale',resolved_at=now() where id=f.id;
        return 'stale';
      end if;
      expected := case when passed_first_mismatch then 'present'::public.att_status
                       else public.status_for_time(f.session_id, trusted_at) end;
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
       where e.session_id=f.session_id and e.event_type='GATE_PERSON_OUT'
         and e.payload->>'student_id'=f.student_id::text
       order by e.observed_at desc,e.event_id desc limit 1;
      if last_out is null or not (last_out_id=any(f.evidence_event_ids)) or exists(
        select 1 from public.edge_events e where e.session_id=f.session_id
         and e.payload->>'student_id'=f.student_id::text and e.observed_at>last_out
         and e.event_type in ('GATE_ENTRY_RECOGNISED','ROOM_SEEN')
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
    flags=case when p_auto and f.proposed_status='absent' and not ('left_no_return'=any(flags))
      then flags||'left_no_return'::text[] else flags end,
    note=left(concat_ws(E'\n',nullif(note,''),
      case when p_auto and f.proposed_status='absent' then 'left without a later return' end,
      'AI review: '||f.reason),1000)
   where session_id=f.session_id and student_id=f.student_id;
  insert into public.attendance_evidence(session_id,student_id,source,source_id,weight,rule_version,detail)
   values(f.session_id,f.student_id,'ai_review',f.id::text,'context',f.model,
     jsonb_build_object('confidence',f.confidence,'reason',f.reason,
       'evidence_event_ids',f.evidence_event_ids,'auto',p_auto));
  update public.ai_review_findings set resolution='applied',resolved_at=now(),resolved_by=auth.uid() where id=f.id;
  return 'applied';
end $$;
revoke all on function public.apply_ai_review_finding(uuid,boolean) from public, anon;
grant execute on function public.apply_ai_review_finding(uuid,boolean) to authenticated, service_role;
