-- Rule G, third evidence: the final room check NAMED every person it counted (people_in_room = people_max =
-- recognised) and this student, already unseen for the stale window, is not among them -> absent (left_no_return).
-- Demo 2026-12-05 (session 13a062cc): jidan walked out without the room camera seeing the exit; the final check
-- counted 4 and recognised all 4 by name (Fahad, Refat, Sourav, Tanim); jidan was only flagged for review.
-- record_final_check now also keeps the recognised student ids (seen_ids).
do $migration$
declare
  d text := pg_get_functiondef('public.record_final_check(uuid,jsonb)'::regprocedure);
  f text := pg_get_functiondef('public.finalize_session(uuid,timestamptz)'::regprocedure);
  old_rc text := $a$'recognised', cardinality(v_seen),$a$;
  new_rc text := $b$'recognised', cardinality(v_seen),
    'seen_ids', to_jsonb(v_seen),$b$;
  old_else text := $a$        else
          update public.attendance
             set flags = case when 'needs_review' = any(flags) then flags else flags || 'needs_review'::text end,$a$;
  new_else text := $b$        elsif s.final_check ? 'seen_ids'
              and (s.final_check->>'recognised')::int > 0
              and (s.final_check->>'people_in_room')::int = (s.final_check->>'recognised')::int
              and (s.final_check->>'people_max')::int = (s.final_check->>'recognised')::int
              and not (s.final_check->'seen_ids' ? r.student_id::text) then
          update public.attendance
             set status = 'absent',
                 flags = case when 'left_no_return' = any(flags) then flags else flags || 'left_no_return'::text end,
                 note = coalesce(note, format('not in the room at the end (last seen %s): the final check counted %s people and recognised every one of them by name',
                                              to_char(r.last_seen at time zone 'Asia/Seoul', 'HH24:MI'),
                                              s.final_check->>'people_in_room')),
                 updated_at = now()
           where session_id = p_session and student_id = r.student_id;
        else
          update public.attendance
             set flags = case when 'needs_review' = any(flags) then flags else flags || 'needs_review'::text end,$b$;
begin
  if strpos(d, old_rc) = 0 then raise exception 'record_final_check text not found'; end if;
  if strpos(f, old_else) = 0 then raise exception 'finalize_session else-branch not found'; end if;
  execute replace(d, old_rc, new_rc);
  execute replace(f, old_else, new_else);
end
$migration$;
