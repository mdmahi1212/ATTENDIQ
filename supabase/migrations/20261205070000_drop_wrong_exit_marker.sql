-- "went out" (gate_out) marker removed at finalize when every named exit of that student is proven wrong: their FACE
-- was recognised in the room from 5 s before to 15 s after the exit, with no door walk-in of theirs in between.
-- Demo 2026-12-05 (session e51105ab): jidan walked out on a body labelled Fahad; Fahad's face was recognised in the
-- room the same second; Fahad never left but showed "went out". Same rule as apps/web/lib/demo-report.ts wrongExitName.
create or replace function public.exit_name_wrong(p_session uuid, p_event uuid)
returns boolean language sql stable security definer set search_path to '' as $$
  select exists (
    select 1 from public.edge_events o
      join public.edge_events b on b.session_id = o.session_id and b.event_type = 'ROOM_SEEN'
                               and b.payload->>'student_id' = o.payload->>'student_id'
                               and coalesce(b.payload->>'via', '') not in ('body', 'reentry_count')
                               and b.observed_at between o.observed_at - interval '5 seconds'
                                                     and o.observed_at + interval '15 seconds'
     where o.event_id = p_event and o.session_id = p_session and o.event_type = 'GATE_PERSON_OUT'
       and o.payload->>'student_id' is not null
       and not exists (select 1 from public.edge_events g
                        where g.session_id = o.session_id and g.event_type = 'GATE_ENTRY_RECOGNISED'
                          and g.payload->>'student_id' = o.payload->>'student_id'
                          and g.observed_at between o.observed_at and b.observed_at));
$$;
revoke all on function public.exit_name_wrong(uuid, uuid) from public, anon, authenticated;

do $migration$
declare
  d text := pg_get_functiondef('public.finalize_session(uuid,timestamptz)'::regprocedure);
  anchor text := $a$  update public.class_sessions set state = 'ended', finalized_at = p_now where id = p_session;$a$;
  fix text := $b$  -- a "went out" marker only when at least one exit of that student was not proven wrong
  update public.attendance a
     set flags = array_remove(a.flags, 'gate_out'), updated_at = now()
   where a.session_id = p_session and 'gate_out' = any(a.flags) and not ('left_no_return' = any(a.flags))
     and not exists (select 1 from public.edge_events o
                      where o.session_id = p_session and o.event_type = 'GATE_PERSON_OUT'
                        and o.payload->>'student_id' = a.student_id::text
                        and not public.exit_name_wrong(p_session, o.event_id));

$b$;
begin
  if strpos(d, anchor) = 0 then
    raise exception 'drop_wrong_exit_marker: anchor not found in finalize_session';
  end if;
  execute replace(d, anchor, fix || anchor);
end
$migration$;
