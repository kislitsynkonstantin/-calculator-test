create or replace function public.test_work_reactions() returns text[]
language sql immutable set search_path = '' as $$
  select array[
    'ok', 'like', 'check', 'right', '❓', '⚠️',
    '🤝', '❌', '❗', '🔍', '⏳', '📅',
    '📝', '✍️', '📎', '📷', '📞', '📌',
    '📐', '📏', '🛠️', '🧱', '🪵', '🏗️',
    '🏠', '🔑', '💰', '💡', '🎯', '⏰', 'bmsk'
  ]::text[];
$$;

-- The work-set check already validates both columns on insert/update.
-- Remove obsolete 121-icon lists without rewriting historical reactions.
alter table public.test_chat_reactions
  drop constraint test_chat_reactions_reaction_check,
  drop constraint test_chat_reactions_earlier_check,
  add constraint test_chat_reactions_earlier_check check (
    earlier = '{}' or (
      reaction is not null and array_ndims(earlier)=1 and array_lower(earlier,1)=1
      and cardinality(earlier) between 1 and 2
      and earlier[1] is distinct from earlier[2]
      and not (reaction = any(earlier))
    )
  );
