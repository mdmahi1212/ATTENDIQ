-- Room-camera marks: arrival time = the last door walk-in that stayed UNIDENTIFIED before the room sighting.
-- Bug (demo 2026-12-05, session 52a4912f): the door sends GATE_PERSON_IN for every walk-in before it names it, so the
-- rule also picked walk-ins that were recognised a second later. Fahad (face missed at the door at 05:29:46) got
-- Nahid's walk-in at 05:29:57.95 as his arrival and was marked late (2 s after the on-time window).
-- Now a walk-in whose door track was recognised within 30 s is not a candidate. Patched in place in apply_edge_events.
do $migration$
declare
  d text := pg_get_functiondef('public.apply_edge_events(uuid,jsonb)'::regprocedure);
  old_sql text := $a$select max(g.ts) into v_arr from public.gate_events g
         where g.session_id = v_sess_id and g.ts <= v_at and g.student_id is null
           and g.event_type in ('GATE_ENTRY_UNKNOWN', 'GATE_PERSON_IN');$a$;
  new_sql text := $b$select max(g.ts) into v_arr from public.gate_events g
         where g.session_id = v_sess_id and g.ts <= v_at and g.student_id is null
           and g.event_type in ('GATE_ENTRY_UNKNOWN', 'GATE_PERSON_IN')
           and not exists (select 1 from public.gate_events k
                            where k.session_id = g.session_id and k.device_id = g.device_id
                              and k.track_id = g.track_id and k.event_type = 'GATE_ENTRY_RECOGNISED'
                              and k.ts between g.ts and g.ts + interval '30 seconds');$b$;
begin
  if strpos(d, old_sql) = 0 then
    raise exception 'room_arrival_unidentified_only: rule not found in apply_edge_events (already applied or changed)';
  end if;
  execute replace(d, old_sql, new_sql);
end
$migration$;
