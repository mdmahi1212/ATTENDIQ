-- Rule G (finalize_session) no longer marks anyone ABSENT from the room count.
-- Demo 2026-12-04 (session e407ba2b): Refat went out, came back, was recognised in the room at 00:25 and 00:26, but
-- the final check counted 3 people (occlusion) while 5 were seated, and rule G marked the "longest unseen" students
-- absent. A people count is not evidence about WHICH person left (docs/ENGINEERING_AUDIT.md, issue R1).
-- Now: those students keep their status and get the flag 'needs_review' with the reason; the professor is asked to
-- check. Also: a final count <= 0 (camera failed, or only staff counted) never triggers the rule (issue R2).
-- Patched in place (only these lines change), so the rest of finalize_session stays exactly as applied before.
do $migration$
declare
  d text := pg_get_functiondef('public.finalize_session(uuid,timestamptz)'::regprocedure);
  n text;
  pairs text[][] := array[
    [$a$    if v_end_cnt is not null and v_excess > 0 then
      perform set_config('app.audit_reason', 'not in the room at the end', true);$a$,
     $b$    if v_end_cnt is not null and v_end_cnt > 0 and v_excess > 0 then
      perform set_config('app.audit_reason', 'not seen in the room at the end: review', true);$b$],
    [$a$           set status = 'absent',
               flags = case when 'left_no_return' = any(flags) then flags else flags || 'left_no_return'::text end,
               note = coalesce(note, format('not seen in the room after %s; %s people were in the room at the end',$a$,
     $b$           set flags = case when 'needs_review' = any(flags) then flags else flags || 'needs_review'::text end,
               note = coalesce(note, format('check: not seen in the room after %s; the room camera counted %s people at the end',$b$],
    [$a$jsonb_build_object('rule', 'not_in_room_at_end', 'last_room_seen', r.last_seen, 'end_count', v_end_cnt));$a$,
     $b$jsonb_build_object('rule', 'not_in_room_at_end', 'decision', 'review', 'last_room_seen', r.last_seen, 'end_count', v_end_cnt));$b$],
    [$a$'left_no_return', 'Students left without the door seeing it',
          format('%s student(s) stopped being seen in the room and the room count at the end was %s. They are marked absent; please check.', v_gone, v_end_cnt),$a$,
     $b$'left_no_return', 'Please check: students not seen at the end',
          format('%s student(s) stopped being seen in the room and the room count at the end was %s. Their status is kept; please confirm who left.', v_gone, v_end_cnt),$b$]
  ];
  i int;
begin
  for i in 1 .. array_length(pairs, 1) loop
    n := replace(d, pairs[i][1], pairs[i][2]);
    if n = d then
      raise exception 'rule_g_review_only: part % not found in finalize_session (already applied or changed)', i;
    end if;
    d := n;
  end loop;
  execute d;
end
$migration$;
