-- Keep the original deletion, reply references and audit records intact.
alter table public.preset_messages
  add column placeholder_hidden_at timestamptz,
  add column placeholder_hidden_by uuid,
  add constraint chat_hidden_deleted_only check (
    (placeholder_hidden_at is null and placeholder_hidden_by is null) or
    (placeholder_hidden_at is not null and placeholder_hidden_by is not null
      and deleted_at is not null and kind = 'msg')
  );

create function public.preset_chat_hide_deleted(p_id uuid)
returns timestamptz language plpgsql security definer set search_path = ''
as $$
declare
  actor uuid := auth.uid();
  role_name text;
  hidden timestamptz;
begin
  select role into role_name from public.profiles where id = actor and is_active;
  if role_name is null or role_name = 'knowledge' then
    raise exception 'Нет доступа' using errcode='42501';
  end if;
  update public.preset_messages m
  set placeholder_hidden_at = now(), placeholder_hidden_by = actor
  where m.id = p_id and m.kind = 'msg' and m.deleted_at is not null
    and m.placeholder_hidden_at is null
    and exists (select from public.preset_chat_members c where c.code=m.code and c.user_id=actor)
    and (role_name='admin' or (
      m.author_id=actor and m.deleted_by=actor and m.created_at >= now()-interval '5 minutes'
      and not exists (select from public.preset_approvals a where a.code=m.code and a.signed_at is not null)
    ))
  returning m.placeholder_hidden_at into hidden;
  if not found then
    raise exception 'Строка недоступна' using errcode='42501';
  end if;
  return hidden;
end;
$$;
revoke all on function public.preset_chat_hide_deleted(uuid) from public, anon;
grant execute on function public.preset_chat_hide_deleted(uuid) to authenticated;
