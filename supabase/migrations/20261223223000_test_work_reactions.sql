create function public.test_work_reactions() returns text[]
language sql immutable set search_path = '' as $$
  select array[
    'ok', 'like', 'check', 'right', '❓', '⚠️',
    '🤝', '❌', '❗', '🔍', '⏳', '📅',
    '📝', '✍️', '📎', '📷', '📞', '📌',
    '📐', '📏', '🛠️', '🧱', '🪵', '🏗️',
    '🏠', '🔑', '💰', '💡', '🎯', '⏰'
  ]::text[];
$$;

-- Preserve historical rows. Enforce the work set for new and updated rows.
alter table public.test_chat_reactions add constraint test_work_reactions_only
  check ((reaction is null or reaction = any(public.test_work_reactions()))
         and earlier <@ public.test_work_reactions()) not valid;

create or replace function public.test_set_chat_reaction(
  p_message uuid, p_code text, p_reaction text, p_add boolean
) returns text[] language plpgsql security invoker set search_path = '' as $$
declare
  who uuid := auth.uid();
  ids text[];
begin
  if p_reaction is null or p_add is null then
    raise exception 'Missing reaction or action';
  end if;
  insert into public.test_chat_reactions(message_id, user_id, code)
    values (p_message, who, p_code)
    on conflict (message_id,user_id) do nothing;
  select case when reaction is null then '{}'::text[] else earlier || reaction end
    into strict ids from public.test_chat_reactions
    where message_id=p_message and user_id=who and code=p_code for update;
  -- Exclude retired icons before applying the three-reaction limit.
  ids := array(select icon from unnest(ids) with ordinality as u(icon,n)
                where icon = any(public.test_work_reactions()) order by n);
  if p_add and not (p_reaction = any(ids)) then
    ids := array_append(ids,p_reaction);
    if cardinality(ids)>3 then ids := ids[2:4]; end if;
  elsif not p_add then
    ids := array_remove(ids,p_reaction);
  else
    return ids;
  end if;
  update public.test_chat_reactions
    set earlier=ids[1:cardinality(ids)-1], reaction=ids[cardinality(ids)]
    where message_id=p_message and user_id=who and code=p_code;
  if not found then raise exception 'Reaction unavailable'; end if;
  return ids;
end $$;
