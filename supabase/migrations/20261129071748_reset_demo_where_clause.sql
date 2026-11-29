-- PostgREST (pg_safeupdate) rejects DELETE without WHERE; reset_demo() is called via the API.
create or replace function public.reset_demo()
 returns jsonb
 language plpgsql
 security definer
 set search_path to ''
as $function$
declare v_sessions int; v_devices int;
begin
  perform set_config('app.audit_reason', 'demo reset', true);
  delete from public.class_sessions where is_simulation or slot_id is null;
  get diagnostics v_sessions = row_count;
  update public.edge_devices set last_seen = null, status = null where last_seen is not null or status is not null;
  get diagnostics v_devices = row_count;
  delete from public.rate_limits where true;
  insert into public.audit_log (actor, action, entity, reason, after)
  values (null, 'reset', 'demo', 'demo reset', jsonb_build_object('sessions', v_sessions, 'devices', v_devices));
  perform set_config('app.audit_reason', '', true);
  return jsonb_build_object('sessions_deleted', v_sessions, 'devices_reset', v_devices);
end $function$;
