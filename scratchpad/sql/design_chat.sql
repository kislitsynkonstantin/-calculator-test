-- Требуется design_shared.sql. Переписка принадлежит публикации проекта.
-- Для отката отключить клиент и отозвать SELECT и EXECUTE, сохранив историю.
begin;

create table public.design_preset_messages (
  id uuid primary key,
  design_id uuid not null references public.design_shared_presets(id),
  author_id uuid not null,
  author_name text not null,
  body text not null check (char_length(body) between 1 and 4000),
  created_at timestamptz not null default clock_timestamp()
);
create index design_messages_recent on public.design_preset_messages (design_id, created_at desc, id desc);
alter table public.design_preset_messages enable row level security;
revoke all on public.design_preset_messages from public, anon, authenticated;
grant select on public.design_preset_messages to authenticated;

-- Политика родительской таблицы уже проверяет профиль сотрудника.
-- Список ролей указан и здесь на случай расширения доступа к самим проектам.
create policy read_design_messages on public.design_preset_messages
  for select to authenticated using (
    exists (select from public.profiles p where p.id = (select auth.uid()) and p.is_active is true
            and p.role in ('admin','editor','manager','specialist'))
    and exists (select from public.design_shared_presets d
                where d.id = design_id and d.is_public)
  );

create function public.send_design_message(p_design_id uuid, p_id uuid, p_body text)
returns public.design_preset_messages
language plpgsql security definer set search_path = '' as $$
declare
  actor uuid := auth.uid();
  actor_name text;
  content text;
  message public.design_preset_messages;
begin
  -- Блокировки до конца записи исключают гонку с отзывом доступа или публикации.
  select coalesce(nullif(btrim(concat_ws(' ', btrim(first_name), btrim(last_name))), ''), 'Сотрудник')
    into actor_name from public.profiles
    where id = actor and is_active is true and role in ('admin','editor','manager','specialist')
    for share;
  if not found then
    raise exception 'Нет доступа к чату' using errcode = '42501';
  end if;
  perform 1 from public.design_shared_presets where id = p_design_id and is_public for share;
  if not found then
    raise exception 'Нет доступа к чату' using errcode = '42501';
  end if;

  -- Те же пробельные символы, что у String.trim(), в том числе неразрывные.
  content := btrim(p_body, E' \t\n\r\f' || chr(11) ||
    U&'\00A0\1680\2000\2001\2002\2003\2004\2005\2006\2007\2008\2009\200A\2028\2029\202F\205F\3000\FEFF');
  if p_id is null or content is null or char_length(content) not between 1 and 4000 then
    raise exception 'Нужны идентификатор и сообщение от 1 до 4000 символов' using errcode = '22023';
  end if;
  insert into public.design_preset_messages (id, design_id, author_id, author_name, body)
    values (p_id, p_design_id, actor, actor_name, content)
    on conflict (id) do nothing returning * into message;
  if not found then
    -- Повтор после потери ответа возвращает ровно прежнюю запись без изменения даты.
    select * into message from public.design_preset_messages
      where id = p_id and design_id = p_design_id and author_id = actor and body = content;
    if not found then
      raise exception 'Не удалось сопоставить сообщение' using errcode = '22023';
    end if;
  end if;
  return message;
end;
$$;
revoke all on function public.send_design_message(uuid,uuid,text) from public, anon, authenticated;
grant execute on function public.send_design_message(uuid,uuid,text) to authenticated;
commit;
