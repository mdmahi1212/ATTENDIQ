-- Rule G review flag: "not seen in the room" now means not seen for max(150 s, 10 % of the class), was max(90 s, 4 %).
-- Demo 2026-12-05 (session 52a4912f): Refat sat with his head down; his face was last recognised 85 s before the end
-- and he was flagged for review although he never left. Nahid (unseen for 5 minutes) is still flagged.
do $migration$
declare
  d text := pg_get_functiondef('public.finalize_session(uuid,timestamptz)'::regprocedure);
  old_sql text := $a$v_stale := greatest(interval '90 seconds', (s.ends_at - s.starts_at) * 0.04);$a$;
  new_sql text := $b$v_stale := greatest(interval '150 seconds', (s.ends_at - s.starts_at) * 0.10);$b$;
begin
  if strpos(d, old_sql) = 0 then
    raise exception 'rule_g_longer_unseen_window: line not found in finalize_session (already applied or changed)';
  end if;
  execute replace(d, old_sql, new_sql);
end
$migration$;
