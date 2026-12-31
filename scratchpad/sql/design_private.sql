-- Личные расчёты проектирования. Публикация остаётся отдельным действием.
-- Для отката отключить синхронизацию и отозвать SELECT и EXECUTE, не удаляя снимки.
begin;

create table public.design_private_presets (
  owner_id uuid not null,
  preset_id text not null check (preset_id ~ '^preset_[a-zA-Z0-9_-]+$'),
  payload jsonb, -- SQL NULL сохраняет номер ревизии после удаления.
  revision integer not null check (revision > 0),
  mutation_id uuid not null,
  updated_at timestamptz not null default clock_timestamp(),
  primary key (owner_id, preset_id)
);

alter table public.design_private_presets enable row level security;
revoke all on public.design_private_presets from public, anon, authenticated;
grant select on public.design_private_presets to authenticated;
create policy read_own_design on public.design_private_presets
  for select to authenticated using (
    owner_id = (select auth.uid())
    and exists (select from public.profiles p
      where p.id = (select auth.uid()) and p.is_active is true
        and p.role in ('admin','editor','manager','specialist'))
  );

create function public.save_design_private(
  p_id text, p_payload jsonb, p_revision integer, p_mutation uuid, p_owner uuid
) returns integer
language plpgsql security definer set search_path = '' as $$
declare
  actor uuid := auth.uid();
  item public.design_private_presets;
  next_revision integer;
begin
  perform 1 from public.profiles where id = actor and actor = p_owner and is_active is true
    and role in ('admin','editor','manager','specialist') for share;
  if not found then
    raise exception 'Нет доступа к проектированию' using errcode = '42501';
  end if;
  if p_id is null or p_id !~ '^preset_[a-zA-Z0-9_-]+$' or p_mutation is null
     or p_revision is null or p_revision < 0 then
    raise exception 'Неверные параметры сохранения' using errcode = '22023';
  end if;
  -- Не пересобираем объект по списку полей: сохраняем весь расчёт и ручные правки.
  if p_payload is not null and (
    jsonb_typeof(p_payload) = 'object' and p_payload->>'id' = p_id
    and jsonb_typeof(p_payload->'name') = 'string' and p_payload->>'name' ~ '[^[:space:]]'
    and jsonb_typeof(p_payload->'localCode') = 'string' and p_payload->>'localCode' ~ '^[0-9]{6}$'
    and p_payload#>>'{state,tech}' = 'design'
    and jsonb_typeof(p_payload#>'{state,design}') = 'object'
    and (p_payload->>'signedAt' is null or
      (jsonb_typeof(p_payload->'signedAt') = 'string' and p_payload->>'signedAt' ~ '[^[:space:]]'))
  ) is not true then
    raise exception 'Неверный формат проекта' using errcode = '22023';
  end if;

  -- Два устройства могут начать с нулевой ревизии. Только одно создаёт строку.
  if p_revision = 0 then
    insert into public.design_private_presets (owner_id, preset_id, payload, revision, mutation_id)
      values (actor, p_id, p_payload, 1, p_mutation)
      on conflict (owner_id, preset_id) do nothing
      returning revision into next_revision;
    if found then return next_revision; end if;
  end if;

  select * into item from public.design_private_presets
    where owner_id = actor and preset_id = p_id for update;
  if not found then
    raise exception 'Проект не найден. Обновите список' using errcode = '40001';
  end if;
  if item.mutation_id = p_mutation then
    if item.payload is distinct from p_payload then
      raise exception 'Повторный запрос содержит другие данные' using errcode = '40001';
    end if;
    return item.revision;
  end if;
  if item.revision <> p_revision then
    raise exception 'Проект изменился. Обновите список' using errcode = '40001';
  end if;

  -- При публикации подписанного проекта уточняются номер, дата подписи и
  -- метаданные публикации. Снимок договора, название и сама подпись защищены.
  if item.payload->>'signedAt' is not null and (
    p_payload->>'signedAt' is null or
    item.payload->'state' is distinct from p_payload->'state' or
    item.payload->'name' is distinct from p_payload->'name'
  ) then
    raise exception 'Подписанный проект нельзя изменить или удалить' using errcode = '42501';
  end if;

  update public.design_private_presets
    set payload = p_payload, revision = revision + 1,
        mutation_id = p_mutation, updated_at = clock_timestamp()
    where owner_id = actor and preset_id = p_id and revision = p_revision
    returning revision into next_revision;
  if not found then
    raise exception 'Проект изменился. Обновите список' using errcode = '40001';
  end if;
  return next_revision;
end;
$$;

revoke all on function public.save_design_private(text,jsonb,integer,uuid,uuid) from public, anon, authenticated;
grant execute on function public.save_design_private(text,jsonb,integer,uuid,uuid) to authenticated;
commit;
