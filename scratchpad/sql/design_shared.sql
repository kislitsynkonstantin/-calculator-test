-- Проектирование хранится отдельно. Старые клиенты не увидят его в preset_links.
-- Для отката сначала отключить этот клиент. Общие снимки не удалять вместе с кодом.
begin;

-- Те же поля, что в designReady. Координаты участка необязательны.
create function public.design_contract_ready(s jsonb)
returns boolean language sql immutable set search_path = '' as $$
  select coalesce(
    s->>'tech' = 'design'
    and case when jsonb_typeof(s->'totalNum') = 'number' then (s->>'totalNum')::numeric > 0 else false end
    and (s#>>'{design,building}' in ('Дом','Баня')
         or (jsonb_typeof(s#>'{design,other}') = 'string' and s#>>'{design,other}' ~ '[^[:space:]]'))
    and not exists (
      select from unnest(array['client','contractNumber','contractDate']) k
      where jsonb_typeof(s->k) is distinct from 'string' or s->>k !~ '[^[:space:]]')
    and not exists (
      select from unnest(array['cdPhone','cdEmail','cdRegAddress','cdBirthDate','cdPassport',
        'cdPassportDate','cdPassportIssuer','cdPassportCode','cdPlotAddress','cdCadastral']) k
      where jsonb_typeof(s->'contractData'->k) is distinct from 'string'
         or s->'contractData'->>k !~ '[^[:space:]]'),
    false);
$$;
revoke all on function public.design_contract_ready(jsonb) from public, anon, authenticated;

create table public.design_shared_presets (
  id uuid primary key default gen_random_uuid(),
  author_id uuid not null,
  author_name text not null,
  preset_id text not null check (preset_id ~ '^preset_[a-zA-Z0-9_-]+$'),
  short_code text not null unique check (short_code ~ '^[0-9]{6}$'),
  name text not null check (name ~ '[^[:space:]]'),
  state jsonb not null check ((state->>'tech' = 'design' and jsonb_typeof(state->'design') = 'object') is true),
  stage text not null check (stage in ('new','active','done')),
  signed_at timestamptz,
  signed_by uuid,
  revision integer not null default 1,
  updated_at timestamptz not null default clock_timestamp(),
  is_public boolean not null default true,
  unique (author_id, preset_id),
  check ((signed_at is null) = (signed_by is null)),
  check (signed_at is null or is_public),
  check ((signed_at is null and stage = 'new') or public.design_contract_ready(state))
);
create index design_shared_recent on public.design_shared_presets (updated_at desc, id) where is_public;
alter table public.design_shared_presets enable row level security;
revoke all on public.design_shared_presets from public, anon, authenticated;
grant select on public.design_shared_presets to authenticated;
-- У роли knowledge есть активный профиль, но нет доступа к калькулятору.
create policy read_shared_design on public.design_shared_presets
  for select to authenticated using (
    is_public and exists (select from public.profiles p where p.id = (select auth.uid()) and p.is_active is true
      and p.role in ('admin','editor','manager','specialist'))
  );

-- Для списков не загружаем паспортные данные, контакты, адреса и платёжные документы.
-- Представление читает таблицу с правами сотрудника и теми же правилами RLS.
grant execute on function public.design_contract_ready(jsonb) to authenticated;
create view public.design_shared_cards with (security_invoker=true) as
  select id, author_id, author_name, preset_id, short_code, name, stage, signed_at,
         updated_at, revision, is_public, public.design_contract_ready(state) as contract_ready,
         jsonb_build_object(
           'tech','design', 'totalNum',state->'totalNum', 'savedAt',state->'savedAt',
           'client',state->>'client', 'manager',state->>'manager', 'contractNumber',state->>'contractNumber',
           'contractDate',state->>'contractDate', 'project',jsonb_build_object('name',state#>>'{project,name}')
         ) as state
  from public.design_shared_presets;
revoke all on public.design_shared_cards from public, anon, authenticated;
grant select on public.design_shared_cards to authenticated;

-- Публикуется только свой снимок. При параллельном сохранении проверяем ревизию
-- под блокировкой. Код и автор сохраняются при каждом обновлении и после отзыва.
create function public.publish_design_preset(
  p_id text, p_code text, p_name text, p_state jsonb, p_revision integer, p_stage text, p_signed boolean
) returns public.design_shared_presets
language plpgsql security definer set search_path = '' as $$
declare
  actor uuid := auth.uid();
  actor_name text;
  item public.design_shared_presets;
  stamp timestamptz;
begin
  select coalesce(nullif(btrim(concat_ws(' ',btrim(first_name),btrim(last_name))),''),'Сотрудник')
  into actor_name from public.profiles where id = actor and is_active is true
    and role in ('admin','editor','manager','specialist') for share;
  if not found then
    raise exception 'Нет доступа к публикации' using errcode='42501';
  end if;
  if p_revision is null or p_revision < 0 or p_signed is null or p_stage is null
     or p_stage not in ('new','active','done') then
    raise exception 'Неверные параметры публикации' using errcode='22023';
  end if;
  if not p_signed and p_stage <> 'new' then
    raise exception 'Сначала отметьте подписание' using errcode='22023';
  end if;
  if p_signed and not public.design_contract_ready(p_state) then
    raise exception 'Заполните данные для договора' using errcode='22023';
  end if;

  select * into item from public.design_shared_presets
    where author_id = actor and preset_id = p_id for update;
  if item.signed_at is not null then
    raise exception 'Подписанный пресет нельзя заменить' using errcode='42501';
  end if;
  if p_revision <> coalesce(item.revision,0)
     and not (p_revision = 0 and item.is_public is false) then
    raise exception 'Пресет изменился. Обновите список' using errcode='40001';
  end if;
  if p_signed then
    stamp := clock_timestamp();
    if p_stage = 'new' then p_stage := 'active'; end if;
  end if;
  if item.id is null then
    insert into public.design_shared_presets
      (author_id,author_name,preset_id,short_code,name,state,stage,signed_at,signed_by)
    values (actor,actor_name,p_id,p_code,p_name,p_state,p_stage,stamp,case when p_signed then actor end)
      returning * into item;
  else
    update public.design_shared_presets
      set name = p_name, state = p_state, stage = p_stage, is_public = true,
          author_name = actor_name, signed_at = stamp, signed_by = case when p_signed then actor end,
          revision = revision+1, updated_at = clock_timestamp()
      where id = item.id returning * into item;
  end if;
  return item;
end;
$$;

-- Подпись фиксирует снимок договора. При дальнейшем движении по доске
-- сохраняются сам расчёт, дата подписания и сотрудник, поставивший отметку.
create function public.change_design_preset(p_id uuid, p_revision integer, p_action text)
returns public.design_shared_presets
language plpgsql security definer set search_path = '' as $$
declare
  actor uuid := auth.uid();
  admin boolean;
  item public.design_shared_presets;
begin
  select coalesce(role = 'admin', false) into admin from public.profiles
    where id = actor and is_active is true
      and role in ('admin','editor','manager','specialist') for share;
  if not found then
    raise exception 'Нет доступа к пресету' using errcode='42501';
  end if;
  select * into item from public.design_shared_presets where id = p_id and is_public for update;
  if not found or not (admin or item.author_id = actor) then
    raise exception 'Нет доступа к изменению пресета' using errcode='42501';
  end if;
  if p_revision is distinct from item.revision then
    raise exception 'Пресет изменился. Обновите список' using errcode='40001';
  end if;
  if p_action = 'retract' then
    if not admin or item.signed_at is not null then
      raise exception 'Отзыв недоступен' using errcode='42501';
    end if;
    item.is_public := false;
  elsif p_action in ('sign','active','new','done') then
    if not public.design_contract_ready(item.state) then
      raise exception 'Заполните данные для договора' using errcode='22023';
    end if;
    if p_action = 'sign' then
      if item.signed_at is not null then return item; end if;
      item.signed_at := clock_timestamp();
      item.signed_by := actor;
      if item.stage = 'new' then item.stage := 'active'; end if;
    else
      if (item.signed_at is null) <> (p_action = 'new') then
        raise exception 'Этап не соответствует статусу договора' using errcode='22023';
      end if;
      if item.stage = p_action then return item; end if;
      item.stage := p_action;
    end if;
  else
    raise exception 'Неизвестное действие' using errcode='22023';
  end if;
  update public.design_shared_presets
    set stage=item.stage, signed_at=item.signed_at, signed_by=item.signed_by, is_public=item.is_public,
        revision=revision+1, updated_at=clock_timestamp()
    where id=item.id returning * into item;
  return item;
end;
$$;

revoke all on function public.publish_design_preset(text,text,text,jsonb,integer,text,boolean) from public, anon, authenticated;
revoke all on function public.change_design_preset(uuid,integer,text) from public, anon, authenticated;
grant execute on function public.publish_design_preset(text,text,text,jsonb,integer,text,boolean) to authenticated;
grant execute on function public.change_design_preset(uuid,integer,text) to authenticated;
commit;
