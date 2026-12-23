-- Only the test client uses this table. Keep messages and review state untouched.
create table public.test_chat_reactions (
  message_id uuid not null references public.preset_messages(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  code text not null,
  -- NULL removes the reaction via UPDATE, preserving the code filter for Realtime.
  reaction text check (reaction in ('ok','like','check','right','laugh','smile')),
  primary key (message_id,user_id)
);
create index test_chat_reactions_code_idx on public.test_chat_reactions(code,message_id,user_id);
create index test_chat_reactions_user_idx on public.test_chat_reactions(user_id);
alter table public.test_chat_reactions enable row level security;
revoke all on public.test_chat_reactions from public, anon, authenticated;
grant select, insert, update on public.test_chat_reactions to authenticated;
-- Invoker's SELECT policies on preset_messages enforce membership and role.
create policy reaction_visible_message on public.test_chat_reactions
  as restrictive for all to authenticated using (
    exists (select 1 from public.preset_messages m
      where m.id=test_chat_reactions.message_id and m.code=test_chat_reactions.code
        and m.kind='msg' and m.deleted_at is null)
  );
create policy reaction_read on public.test_chat_reactions for select to authenticated using (true);
create policy reaction_insert on public.test_chat_reactions for insert to authenticated
  with check (user_id=(select auth.uid()));
create policy reaction_change on public.test_chat_reactions for update to authenticated
  using (user_id=(select auth.uid())) with check (user_id=(select auth.uid()));
alter publication supabase_realtime add table public.test_chat_reactions;
