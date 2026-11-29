-- Second, more accurate face recogniser (antelopev2 glintr100, ResNet-100 / Glint360K) next to buffalo_l
-- (user decision 2026-11-29: keep both). Every enrolled photo stores both embeddings once the student re-enrolls;
-- matching uses v2 where the student has it, else v1. Existing rows keep embedding_v2 = null and still work.
alter table public.face_embeddings add column if not exists embedding_v2 extensions.vector(512);

create or replace function public.store_face_enrollment(p_student uuid, p_embeddings jsonb, p_status text,
  p_note text, p_replace boolean, p_model text)
 returns jsonb
 language plpgsql
 security definer
 set search_path to ''
as $function$
declare
  v_count int;
  v_template extensions.vector;
begin
  if p_status not in ('active', 'review') then
    raise exception 'invalid status %', p_status using errcode = '22023';
  end if;
  if jsonb_typeof(p_embeddings) is distinct from 'array' or jsonb_array_length(p_embeddings) < 1 then
    raise exception 'no embeddings' using errcode = '22023';
  end if;
  if not exists (select 1 from public.profiles where id = p_student and role = 'student' and is_active) then
    raise exception 'not an active student' using errcode = '42501';
  end if;

  perform set_config('app.actor', p_student::text, true);
  perform set_config('app.audit_reason', 'face enrollment', true);

  if p_replace then
    delete from public.face_embeddings where student_id = p_student;
  end if;

  insert into public.face_embeddings (student_id, embedding, embedding_v2, quality, pose)
  select p_student, ((e->'embedding')::text)::extensions.vector(512),
         case when jsonb_typeof(e->'embedding_v2') = 'array' then ((e->'embedding_v2')::text)::extensions.vector(512) end,
         (e->>'quality')::real, e->>'pose'
  from jsonb_array_elements(p_embeddings) e;

  select count(*), extensions.l2_normalize(extensions.avg(embedding))
    into v_count, v_template
  from public.face_embeddings where student_id = p_student;

  insert into public.face_profiles (student_id, status, template, enrolled_at, model_version, review_note, updated_at)
  values (p_student, p_status, v_template, now(), p_model, p_note, now())
  on conflict (student_id) do update
    set status = excluded.status, template = excluded.template, enrolled_at = excluded.enrolled_at,
        model_version = excluded.model_version, review_note = excluded.review_note, updated_at = now();

  perform set_config('app.audit_reason', '', true);
  return jsonb_build_object('embeddings', v_count, 'status', p_status);
end $function$;

create or replace function public.session_gallery(p_session uuid)
 returns jsonb
 language sql
 stable
 set search_path to 'public', 'extensions'
as $function$
  select jsonb_build_object('students', coalesce(jsonb_agg(g order by g->>'id'), '[]'::jsonb))
  from (
    select jsonb_build_object(
      'id', p.id,
      'name_initials', (select string_agg(left(w, 1), '') from regexp_split_to_table(trim(p.full_name), '\s+') w),
      'embeddings', (select jsonb_agg(to_jsonb(fe.embedding::real[]) order by fe.id)
                     from public.face_embeddings fe where fe.student_id = p.id),
      'embeddings_v2', (select coalesce(jsonb_agg(to_jsonb(fe.embedding_v2::real[]) order by fe.id), '[]'::jsonb)
                        from public.face_embeddings fe where fe.student_id = p.id and fe.embedding_v2 is not null)) as g
    from public.class_sessions s
    join public.enrollments e on e.section_id = s.section_id
      and e.starts_on <= s.session_date and (e.ends_on is null or e.ends_on >= s.session_date)
    join public.profiles p on p.id = e.student_id and p.is_active
    join public.face_profiles fp on fp.student_id = p.id and fp.status = 'active'
    where s.id = p_session
      and exists (select 1 from public.face_embeddings fe where fe.student_id = p.id)
  ) x
$function$;

-- 1:1 self-verify: v2 when both the live face and the student's enrollment have it, else v1.
create or replace function public.match_face_best(p_student uuid, p_embedding extensions.vector,
  p_embedding_v2 extensions.vector default null)
 returns jsonb
 language sql
 stable
 set search_path to 'public', 'extensions'
as $function$
  select case
    when p_embedding_v2 is not null and exists (select 1 from public.face_embeddings
                                                where student_id = p_student and embedding_v2 is not null)
      then jsonb_build_object('model', 'glintr100',
             'score', (select max(1 - (e.embedding_v2 <=> p_embedding_v2))::real from public.face_embeddings e
                        where e.student_id = p_student and e.embedding_v2 is not null))
    else jsonb_build_object('model', 'buffalo_l',
             'score', (select max(1 - (e.embedding <=> p_embedding))::real from public.face_embeddings e
                        where e.student_id = p_student))
  end
$function$;
revoke all on function public.match_face_best(uuid, extensions.vector, extensions.vector) from public, anon, authenticated;
grant execute on function public.match_face_best(uuid, extensions.vector, extensions.vector) to service_role;
