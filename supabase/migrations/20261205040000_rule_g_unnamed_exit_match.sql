-- Rule G: a student who stopped being seen is marked ABSENT (left_no_return) only with an individual exit:
-- an exit the room camera SAW but could not name (GATE_PERSON_OUT without student_id: body without a face, or a
-- body whose name was doubted because that student was still in the room) within 120 s after this student's last
-- room sighting. Each unnamed exit is used for one student only. Everyone else keeps the review flag.
-- Demo 2026-12-05 (session 90c1ab40): Nahid walked out at 05:42:22 on a body track that carried Fahad's name (Fahad
-- stayed); the exit was correctly left unnamed, Nahid was never seen again, and was only flagged for review.
do $migration$
declare
  d text := pg_get_functiondef('public.finalize_session(uuid,timestamptz)'::regprocedure);
  old_block text := $a$        update public.attendance
           set flags = case when 'needs_review' = any(flags) then flags else flags || 'needs_review'::text end,
               note = coalesce(note, format('check: not seen in the room after %s; the room camera counted %s people at the end',
                                            to_char(r.last_seen at time zone 'Asia/Seoul', 'HH24:MI'), v_end_cnt)),
               updated_at = now()
         where session_id = p_session and student_id = r.student_id;$a$;
  new_block text := $b$        select o.event_id into v_out_id from public.edge_events o
         where o.session_id = p_session and o.event_type = 'GATE_PERSON_OUT'
           and o.payload->>'student_id' is null
           and o.observed_at between r.last_seen and r.last_seen + interval '120 seconds'
           and not (o.event_id = any(v_used_outs))
         order by o.observed_at limit 1;
        if v_out_id is not null then
          v_used_outs := v_used_outs || v_out_id;
          update public.attendance
             set status = 'absent',
                 flags = case when 'left_no_return' = any(flags) then flags else flags || 'left_no_return'::text end,
                 note = coalesce(note, format('left at %s (an exit the camera saw but could not name; never seen in the room again)',
                                              to_char((select observed_at from public.edge_events where event_id = v_out_id)
                                                      at time zone 'Asia/Seoul', 'HH24:MI'))),
                 updated_at = now()
           where session_id = p_session and student_id = r.student_id;
        else
          update public.attendance
             set flags = case when 'needs_review' = any(flags) then flags else flags || 'needs_review'::text end,
                 note = coalesce(note, format('check: not seen in the room after %s; the room camera counted %s people at the end',
                                              to_char(r.last_seen at time zone 'Asia/Seoul', 'HH24:MI'), v_end_cnt)),
                 updated_at = now()
           where session_id = p_session and student_id = r.student_id;
        end if;$b$;
  old_ev text := $a$'decision', 'review', $a$;
  new_ev text := $b$'decision', case when v_out_id is null then 'review' else 'left_unnamed_exit' end, 'exit_event', v_out_id, $b$;
  old_msg text := $a$Their status is kept; please confirm who left.$a$;
  new_msg text := $b$Matched to an exit the camera saw: marked absent; the others keep their status. Please confirm.$b$;
begin
  if strpos(d, old_block) = 0 or strpos(d, old_ev) = 0 or strpos(d, old_msg) = 0 then
    raise exception 'rule_g_unnamed_exit_match: expected text not found in finalize_session';
  end if;
  d := replace(d, old_block, new_block);
  d := replace(d, old_ev, new_ev);
  d := replace(d, old_msg, new_msg);
  d := regexp_replace(d, E'\ndeclare\n', E'\ndeclare\n  v_out_id   uuid;\n  v_used_outs uuid[] := ''{}'';\n');
  execute d;
end
$migration$;
