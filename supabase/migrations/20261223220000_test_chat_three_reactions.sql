-- The existing nullable reaction remains the newest one. Old rows need no rewrite.
alter table public.test_chat_reactions
  add column earlier text[] not null default '{}',
  add constraint test_chat_reactions_earlier_check check (
    earlier = '{}' or (
      reaction is not null and array_ndims(earlier)=1 and array_lower(earlier,1)=1
      and cardinality(earlier) between 1 and 2
      and earlier <@ array[
        'ok', 'like', 'check', 'right', 'laugh', 'smile', '📐', '🛠️', '🏠', '🧱', '🪵', '📏', '📝', '📅', '📎', '📷', '🔍', '💡', '⚠️', '❌', '❓', '❗', '⏳', '📌', '🤝', '🏗️', '🏆', '🎯', '💰', '📞', '✍️', '🔑', '😄', '😁', '🤣', '😊', '😉', '😍', '🥰', '😎', '🤩', '🥳', '🤔', '🫡', '🤨', '😐', '🙄', '😬', '😅', '😴', '🤓', '🥴', '😮', '😱', '🤯', '😢', '😭', '😡', '🤬', '🤡', '👻', '👎', '👏', '🙌', '🙏', '💪', '👋', '✌️', '🤞', '👊', '🤟', '🫶', '👉', '👀', '❤️', '🧡', '💛', '💚', '💙', '💜', '🖤', '🤍', '❤️‍🔥', '💔', '💕', '💖', '💯', '🔥', '✨', '⚡', '☀️', '🌚', '🌈', '❄️', '🌲', '🌿', '🍀', '🕊️', '🐳', '🐈', '🐕', '🐝', '🦊', '🐻', '🌹', '🎉', '🎊', '🥇', '🎁', '🎈', '🍾', '🥂', '🍰', '☕', '🍓', '🌭', '🍕', '🚀', '💤', '⏰', '⭐'
      ]::text[]
      and earlier[1] is distinct from earlier[2]
      and not (reaction = any(earlier))
    )
  );

-- Serialize concurrent devices on the participant's row. Repeat requests express
-- the desired state, so retrying an addition cannot remove the same icon.
create function public.test_set_chat_reaction(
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
revoke all on function public.test_set_chat_reaction(uuid,text,text,boolean) from public, anon;
grant execute on function public.test_set_chat_reaction(uuid,text,text,boolean) to authenticated;
