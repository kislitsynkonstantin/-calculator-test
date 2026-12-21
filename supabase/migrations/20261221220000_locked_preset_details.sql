-- Отдельный путь для закрытого общего расчёта. Прямая запись по-прежнему запрещена RLS.
begin;
-- Вызывается явно из функций новой сборки. Нет триггера на записи с других сайтов.
create function public.test_contract_title(title text, old_no text, new_no text)
returns text language sql immutable set search_path = '' as $$
  select case when btrim(new_no) ~ '^[0-9]+$'
    then '#' || btrim(new_no) || ' ' || regexp_replace(title,'^(#[0-9]+[[:space:]]+)+','')
    when btrim(old_no) ~ '^[0-9]+$' then regexp_replace(title,'^#' || btrim(old_no) || '[[:space:]]+','')
    else title end
$$;
revoke all on function public.test_contract_title(text,text,text) from public,anon,authenticated;

create function public.update_locked_preset_details(
  p_code text, p_updated_at timestamptz, p_section text, p_patch jsonb
) returns boolean
language plpgsql security definer set search_path = ''
as $$
declare
  actor uuid := auth.uid();
  r public.preset_links%rowtype;
  snap jsonb;
  part jsonb;
  allowed text[];
begin
  if actor is null or not exists (
    select 1 from public.profiles where id = actor and is_active
      and role in ('admin','manager','editor','specialist')
  ) then raise insufficient_privilege; end if;

  case p_section
    when 'req' then allowed := array['manager','client','contractNumber','contractDate','contractData'];
    when 'canvas' then allowed := array['canvasImages','canvasImageUrls'];
    when 'imagesPrint' then allowed := array['images'];
    else raise invalid_parameter_value;
  end case;
  if jsonb_typeof(p_patch) is distinct from 'object' or p_patch = '{}'::jsonb
     or p_patch - allowed <> '{}'::jsonb
     or (p_section = 'canvas' and (p_patch ?& allowed or jsonb_typeof(coalesce(p_patch->'canvasImageUrls',p_patch->'canvasImages')) <> 'array'))
     or (p_section = 'imagesPrint' and jsonb_typeof(p_patch->'images') <> 'boolean')
     or (p_section = 'req' and exists (
       select from jsonb_each(p_patch) where jsonb_typeof(value) <>
       case when key='contractData' then 'object' else 'string' end
     ))
  then raise invalid_parameter_value; end if;

  select * into r from public.preset_links
    where short_code=p_code and is_public and locked for update;
  if not found or exists (select from public.preset_approvals where code=p_code and signed_at is not null)
    then raise insufficient_privilege; end if;
  if r.updated_at is distinct from p_updated_at then return false; end if;

  snap := coalesce(r.state,'{}'::jsonb);
  if jsonb_typeof(snap)='string' then snap := (snap #>> '{}')::jsonb; end if;
  if jsonb_typeof(snap)<>'object' then raise invalid_parameter_value; end if;
  if p_section='req' then
    if p_patch ? 'contractNumber' then
      r.name := public.test_contract_title(r.name,coalesce(r.requisites->>'contractNumber',snap->>'contractNumber'),p_patch->>'contractNumber');
    end if;
    r.requisites := coalesce(r.requisites,'{}'::jsonb) || p_patch;
    snap := snap || p_patch;
  else
    part := coalesce(r.spec_state,'{}'::jsonb);
    if p_section='canvas' then
      part := (part - allowed) || p_patch;
      snap := (snap - allowed) || p_patch;
    else
      part := jsonb_set(part,'{printDoc}',coalesce(part->'printDoc',snap->'printDoc','{}'::jsonb) || p_patch);
      snap := jsonb_set(snap,'{printDoc}',coalesce(snap->'printDoc',part->'printDoc','{}'::jsonb) || p_patch);
    end if;
    r.spec_state := part;
  end if;
  update public.preset_links set name=r.name, state=snap, requisites=r.requisites, spec_state=r.spec_state,
    updated_at=now(), last_edited_at=now(), last_edited_by=actor where short_code=p_code;
  return true;
end;
$$;
revoke all on function public.update_locked_preset_details(text,timestamptz,text,jsonb) from public, anon;
grant execute on function public.update_locked_preset_details(text,timestamptz,text,jsonb) to authenticated;
commit;
