-- После design_shared.sql, design_private.sql и design_chat.sql.
-- Только новые подтверждённые записи. Для отключения снять триггеры и доступ
-- к функции чтения. Не удалять историю вместе с приложением.
begin;
create table public.design_journal_entries (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default clock_timestamp(),
  owner_id uuid not null,
  preset_id text not null,
  shared_id uuid,
  actor_id uuid,
  request_id uuid,
  unique(actor_id,request_id),
  actor_name text not null,
  title text not null,
  details jsonb not null check (jsonb_typeof(details) = 'array')
);
create index design_journal_own on public.design_journal_entries(owner_id,preset_id,id desc);
create index design_journal_public on public.design_journal_entries(shared_id,id desc) where shared_id is not null;
alter table public.design_journal_entries enable row level security;
revoke all on public.design_journal_entries from public,anon,authenticated;
revoke all on sequence public.design_journal_entries_id_seq from public,anon,authenticated;

-- Единственные значения снимка, которые показываем дословно, — числа в
-- известных числовых полях. Ни ключи из снимков, ни свободный текст не выводим.
create function public.design_log_number(v text, divisor integer default 1)
returns text language sql immutable set search_path='' as $$
  select case when v ~ '^[0-9]{1,16}([.,][0-9]{1,4})?$'
    then replace(trim_scale(replace(v,',','.')::numeric / divisor)::text,'.',',') end;
$$;
revoke all on function public.design_log_number(text,integer) from public,anon,authenticated;

-- У автоматической ставки нет поля rateKop. Берём стоимость из того же снимка,
-- чтобы не пересчитывать старые проекты по сегодняшним тарифам.
create function public.design_log_rate(s jsonb)
returns text language sql immutable set search_path='' as $$
  select coalesce(public.design_log_number(s#>>'{design,rateKop}',100),
    replace(trim_scale(round(
      replace(public.design_log_number(s->>'totalNum'),',','.')::numeric /
      nullif(replace(public.design_log_number(s#>>'{design,area}'),',','.')::numeric,0),2))::text,'.',','));
$$;
revoke all on function public.design_log_rate(jsonb) from public,anon,authenticated;

create function public.design_log_details(a jsonb,b jsonb)
returns text[] language plpgsql immutable set search_path='' as $$
declare
  lines text[] := '{}';
  r record;
  before_text text;
  after_text text;
  n integer;
  invoice_changed boolean := false;
  cash_changed boolean := false;
  plan_changed boolean := false;
  x jsonb := a->'design';
  y jsonb := b->'design';
  old_amounts jsonb := a#>'{ppState,1,amounts}';
  new_amounts jsonb := b#>'{ppState,1,amounts}';
begin
  for r in select * from (values
    ('totalNum','Стоимость проекта',' ₽',1),
    ('design.area','Площадь',' м²',1),
    ('design.rateKop','Цена за м²',' ₽/м²',100),
    ('design.override','Стоимость вручную',' ₽',1),
    ('design.days.sketch','Срок ЭП',' раб. дн.',1),
    ('design.days.ar','Срок АР',' раб. дн.',1),
    ('design.days.kr','Срок КР и разбрусовки',' раб. дн.',1),
    ('design.days.structure','Срок КР',' раб. дн.',1),
    ('design.days.timber','Срок разбрусовки',' раб. дн.',1),
    ('design.days.eng','Срок инженерных сетей и электрики',' раб. дн.',1),
    ('design.days.networks','Срок инженерных сетей',' раб. дн.',1),
    ('design.days.electric','Срок электрики',' раб. дн.',1)
  ) v(path,label,unit,divisor) loop
    before_text := public.design_log_number(a#>>string_to_array(r.path,'.'),r.divisor);
    after_text := public.design_log_number(b#>>string_to_array(r.path,'.'),r.divisor);
    -- Начальные сроки renderStages не хранятся в days до первой ручной правки.
    if r.path = 'design.rateKop' then
      before_text := public.design_log_rate(a);
      after_text := public.design_log_rate(b);
    elsif r.path = 'design.days.ar' then
      if x->'selected' @> '[0]' then before_text := coalesce(before_text,'20'); end if;
      if y->'selected' @> '[0]' then after_text := coalesce(after_text,'20'); end if;
    elsif r.path = 'design.days.kr' then
      if x->'selected' @> '[1,2]' then before_text := coalesce(before_text,'25'); end if;
      if y->'selected' @> '[1,2]' then after_text := coalesce(after_text,'25'); end if;
    elsif r.path = 'design.days.eng' then
      if x->'selected' @> '[3,4]' then before_text := coalesce(before_text,'20'); end if;
      if y->'selected' @> '[3,4]' then after_text := coalesce(after_text,'20'); end if;
    end if;
    if before_text is distinct from after_text then
      lines := array_append(lines,r.label||': '||coalesce(before_text,'—')||' → '||coalesce(after_text,'—')||r.unit);
    end if;
  end loop;
  for r in select * from (values (0,'АР'),(1,'КР'),(2,'Разбрусовка'),(3,'Инженерные сети'),(4,'Электрооборудование')) v(idx,label) loop
    if coalesce(x->'selected' @> jsonb_build_array(r.idx),false) <>
       coalesce(y->'selected' @> jsonb_build_array(r.idx),false) then
      lines := array_append(lines,r.label||case when y->'selected' @> jsonb_build_array(r.idx)
        then ': исключено → включено' else ': включено → исключено' end);
    end if;
  end loop;
  -- Изменение полей заказчика, документов, адресов и дат отмечаем без значений.
  for r in select * from (values
    ('design.other','Название объекта'),('design.kind','Вид проекта'),
    ('design.technology','Технология'),('manager','Менеджер'),('client','ФИО заказчика'),
    ('contactId','Привязка контакта'),('contractNumber','Номер договора'),('contractDate','Дата договора'),
    ('contractData.cdPhone','Телефон'),('contractData.cdEmail','Электронная почта'),
    ('contractData.cdRegAddress','Адрес регистрации'),('contractData.cdBirthDate','Дата рождения'),
    ('contractData.cdPassport','Серия и номер паспорта'),('contractData.cdPassportDate','Дата выдачи паспорта'),
    ('contractData.cdPassportIssuer','Кем выдан паспорт'),('contractData.cdPassportCode','Код подразделения'),
    ('contractData.cdPlotAddress','Адрес участка'),('contractData.cdCadastral','Кадастровый номер'),
    ('contractData.cdPlotCoords','Координаты участка'),('contractData.cdContractNumKar','Номер основного договора'),
    ('contractData.cdContractNumO','Номер договора отделки'),
    ('paymentOverride.mode','Способ оплаты'),('invoice.byContract.1.number','Номер счёта'),
    ('invoice.byContract.1.date','Дата счёта'),('cashOrder.номер','Номер приходника'),
    ('cashOrder.дата','Дата приходника'),('cashOrder.отмечены','Выбор платежей'),
    ('cashOrder.суммы','Суммы документа'),('ppState.1.pcts','Доли платежей')
  ) v(path,label) loop
    before_text := nullif(btrim(a#>>string_to_array(r.path,'.')),'');
    after_text := nullif(btrim(b#>>string_to_array(r.path,'.')),'');
    if before_text is distinct from after_text then
      invoice_changed := invoice_changed or r.path like 'invoice.%';
      cash_changed := cash_changed or r.path like 'cashOrder.%';
      plan_changed := plan_changed or r.path like 'ppState.%';
      lines := array_append(lines,r.label||case when after_text is null then ': очищено'
        when before_text is null then ': заполнено' else ': изменено' end);
    end if;
  end loop;
  if a->'contractsConfig' is distinct from b->'contractsConfig' then
    lines := array_append(lines,'Изменены условия платежей');
  end if;
  if old_amounts is distinct from new_amounts then
    n := greatest(case when jsonb_typeof(old_amounts)='array' then jsonb_array_length(old_amounts) else 0 end,
                  case when jsonb_typeof(new_amounts)='array' then jsonb_array_length(new_amounts) else 0 end);
    for i in 0..least(n,30)-1 loop
      before_text := public.design_log_number(old_amounts->>i);
      after_text := public.design_log_number(new_amounts->>i);
      if before_text is distinct from after_text then
        plan_changed := true;
        lines := array_append(lines,'Платёж № '||(i+1)||': '||coalesce(before_text,'—')||' → '||coalesce(after_text,'—')||' ₽');
      end if;
    end loop;
  end if;
  if not invoice_changed and a->'invoice' is distinct from b->'invoice' then
    lines := array_append(lines,'Изменены данные счёта');
  end if;
  if not cash_changed and a->'cashOrder' is distinct from b->'cashOrder' then
    lines := array_append(lines,'Изменены данные приходника');
  end if;
  if (not plan_changed or n>30) and a->'ppState' is distinct from b->'ppState' then
    lines := array_append(lines,'Изменён план платежей');
  end if;
  return lines;
end;
$$;
revoke all on function public.design_log_details(jsonb,jsonb) from public,anon,authenticated;

create function public.record_design_journal()
returns trigger language plpgsql security definer set search_path='' as $$
declare
  owner_key uuid;
  preset_key text;
  shared_key uuid;
  actor uuid := auth.uid();
  employee text;
  heading text;
  lines text[] := '{}';
  a jsonb;
  b jsonb;
begin
  if tg_table_name = 'design_preset_messages' then
    select author_id,preset_id into strict owner_key,preset_key
      from public.design_shared_presets where id=new.design_id;
    shared_key := new.design_id;
    heading := 'Отправлено сообщение в чат';
  elsif tg_table_name = 'design_shared_presets' then
    owner_key := new.author_id;
    preset_key := new.preset_id;
    shared_key := new.id;
    if tg_op='INSERT' then
      heading := 'Пресет опубликован';
      if new.signed_at is not null then lines := array_append(lines,'Договор подписан'); end if;
    elsif not new.is_public then
      heading := 'Публикация снята';
    else
      heading := case when not old.is_public then 'Пресет опубликован повторно'
        when old.signed_at is null and new.signed_at is not null then 'Договор подписан'
        when old.stage is distinct from new.stage then 'Изменён этап проекта'
        else 'Публикация обновлена' end;
      lines := public.design_log_details(old.state,new.state);
      if old.name is distinct from new.name then lines := array_append(lines,'Пресет переименован'); end if;
      if old.stage is distinct from new.stage then
        lines := array_append(lines,case new.stage when 'done' then 'Завершён' when 'active' then 'В работе' else 'К подписанию' end);
      end if;
    end if;
  else
    owner_key := new.owner_id;
    preset_key := new.preset_id;
    b := new.payload;
    if tg_op='UPDATE' then a := old.payload; end if;
    if b is null then
      heading := 'Пресет удалён';
    elsif a is null then
      heading := case when tg_op='INSERT' then 'Пресет создан' else 'Пресет восстановлен' end;
      if b->>'signedAt' is not null then lines := array_append(lines,'Договор подписан'); end if;
    else
      heading := 'Изменения в пресете';
      if a->>'name' is distinct from b->>'name' then lines := array_append(lines,'Пресет переименован'); end if;
      if a->'starred' is distinct from b->'starred' then
        lines := array_append(lines,case when b->>'starred'='true' then 'Добавлен в избранное' else 'Убран из избранного' end);
      end if;
      -- Подпись и этап опубликованной версии записывает триггер публикации.
      if b#>>'{publication,id}' is null then
        if a->>'signedAt' is null and b->>'signedAt' is not null then
          lines := array_append(lines,'Договор подписан');
        end if;
        if a->>'designStage' is distinct from b->>'designStage' then
          lines := array_append(lines,case b->>'designStage' when 'done' then 'Завершён' when 'active' then 'В работе' else 'К подписанию' end);
        end if;
      end if;
      -- В опубликованный снимок не входят два служебных номера строительства.
      -- Их отсутствие при получении подписанной копии не означает правку договора.
      if b#>>'{publication,id}' is not null and a->>'signedAt' is null and b->>'signedAt' is not null then
        a := a #- '{state,contractData,cdContractNumKar}' #- '{state,contractData,cdContractNumO}';
        b := b #- '{state,contractData,cdContractNumKar}' #- '{state,contractData,cdContractNumO}';
      end if;
      lines := lines || public.design_log_details(a->'state',b->'state');
      if cardinality(lines)=0 then
        if ((a->'state') - 'savedAt') is not distinct from ((b->'state') - 'savedAt') then return null; end if;
        lines := array_append(lines,'Изменены параметры проекта');
      end if;
      if cardinality(lines)=1 then heading := lines[1]; lines := '{}'; end if;
    end if;
  end if;
  select nullif(btrim(concat_ws(' ',btrim(first_name),btrim(last_name))),'')
    into employee from public.profiles where id=actor;
  insert into public.design_journal_entries(owner_id,preset_id,shared_id,actor_id,actor_name,title,details)
    values(owner_key,preset_key,shared_key,actor,coalesce(employee,'Сотрудник'),heading,to_jsonb(lines));
  return null;
end;
$$;
revoke all on function public.record_design_journal() from public,anon,authenticated;

create trigger design_private_log after insert or update on public.design_private_presets
  for each row execute function public.record_design_journal();
create trigger design_shared_log after insert or update on public.design_shared_presets
  for each row execute function public.record_design_journal();
create trigger design_chat_log after insert on public.design_preset_messages
  for each row execute function public.record_design_journal();

create function public.design_journal(p_preset text,p_shared uuid,p_before bigint default null)
returns table(id bigint,created_at timestamptz,actor_name text,title text,details jsonb)
language plpgsql stable security definer set search_path='' as $$
declare actor uuid := auth.uid();
begin
  if (p_preset is null) = (p_shared is null) then return; end if;
  if not exists(select from public.profiles p where p.id=actor and p.is_active is true
      and p.role in ('admin','editor','manager','specialist')) then return; end if;
  if p_preset is not null then
    return query select e.id,e.created_at,e.actor_name,e.title,e.details
      from public.design_journal_entries e where e.owner_id=actor and e.preset_id=p_preset
      and (p_before is null or e.id<p_before) order by e.id desc limit 50;
  elsif exists(select from public.design_shared_presets d where d.id=p_shared and (d.is_public or d.author_id=actor)) then
    return query select e.id,e.created_at,e.actor_name,e.title,e.details
      from public.design_journal_entries e where e.shared_id=p_shared
      and (p_before is null or e.id<p_before) order by e.id desc limit 50;
  end if;
end;
$$;
revoke all on function public.design_journal(text,uuid,bigint) from public,anon,authenticated;
grant execute on function public.design_journal(text,uuid,bigint) to authenticated;

-- Для операций без изменения снимка клиент передаёт только тип действия.
create function public.design_journal_action(p_preset text,p_shared uuid,p_action text,
    p_request uuid default gen_random_uuid(),p_user uuid default auth.uid())
returns void language plpgsql security definer set search_path='' as $$
declare
  actor uuid := auth.uid();
  employee text;
  owner_key uuid;
  preset_key text;
  heading text;
begin
  if actor is distinct from p_user or p_request is null then
    raise exception 'Нет доступа к журналу' using errcode='42501';
  end if;
  heading := case p_action when 'open' then 'Пресет открыт' when 'print' then 'Отправлено на печать'
    when 'export' then 'Выполнена выгрузка' when 'save' then 'Пресет сохранён' end;
  if heading is null or (p_preset is null) = (p_shared is null) then
    raise exception 'Неизвестное действие или не указан проект' using errcode='22023';
  end if;
  select nullif(btrim(concat_ws(' ',btrim(first_name),btrim(last_name))),'')
    into employee from public.profiles where id=actor and is_active is true
      and role in ('admin','editor','manager','specialist') for share;
  if not found then raise exception 'Нет доступа к журналу' using errcode='42501'; end if;
  if p_preset is not null then
    select owner_id,preset_id into owner_key,preset_key from public.design_private_presets
      where owner_id=actor and preset_id=p_preset and payload is not null for share;
  else
    select author_id,preset_id into owner_key,preset_key from public.design_shared_presets
      where id=p_shared and is_public for share;
  end if;
  if owner_key is null then raise exception 'Нет доступа к журналу' using errcode='42501'; end if;
  insert into public.design_journal_entries(owner_id,preset_id,shared_id,actor_id,actor_name,title,details,request_id)
    values(owner_key,preset_key,p_shared,actor,coalesce(employee,'Сотрудник'),heading,'[]',p_request)
    on conflict(actor_id,request_id) do nothing;
end;
$$;
revoke all on function public.design_journal_action(text,uuid,text,uuid,uuid) from public,anon,authenticated;
grant execute on function public.design_journal_action(text,uuid,text,uuid,uuid) to authenticated;
commit;
