-- Rule G exit match (20261205040000) also uses exits whose NAME was proven wrong: the named student was recognised in
-- the room again more than 20 s after that exit (so they did not leave; the body track carried the wrong name).
-- Demo 2026-12-05 (session e5caaed2): jidan walked out at 06:23:52 on a body named Fahad (Fahad had his head down, so
-- the edge could not doubt the name in time); Fahad was seen in the room later, jidan never again -> jidan left.
do $migration$
declare
  d text := pg_get_functiondef('public.finalize_session(uuid,timestamptz)'::regprocedure);
  old_sql text := $a$         where o.session_id = p_session and o.event_type = 'GATE_PERSON_OUT'
           and o.payload->>'student_id' is null
           and o.observed_at between r.last_seen and r.last_seen + interval '120 seconds'$a$;
  new_sql text := $b$         where o.session_id = p_session and o.event_type = 'GATE_PERSON_OUT'
           and (o.payload->>'student_id' is null
                or exists (select 1 from public.edge_events b
                            where b.session_id = p_session and b.event_type = 'ROOM_SEEN'
                              and b.payload->>'student_id' = o.payload->>'student_id'
                              and b.observed_at > o.observed_at + interval '20 seconds'))
           and o.observed_at between r.last_seen and r.last_seen + interval '120 seconds'$b$;
  old_note text := $a$(an exit the camera saw but could not name; never seen in the room again)$a$;
  new_note text := $b$(an exit the camera saw without a reliable name; never seen in the room again)$b$;
begin
  if strpos(d, old_sql) = 0 or strpos(d, old_note) = 0 then
    raise exception 'rule_g_contradicted_exit_name: expected text not found in finalize_session';
  end if;
  execute replace(replace(d, old_sql, new_sql), old_note, new_note);
end
$migration$;
