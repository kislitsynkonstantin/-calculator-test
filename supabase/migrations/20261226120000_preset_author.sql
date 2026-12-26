-- Меняется только автор ссылки. Отправитель, согласование и снимки остаются прежними.
create table public.preset_author_history (
  code text not null,
  changed_at timestamptz not null default clock_timestamp(),
  changed_by uuid not null,
  previous_id uuid,
  previous_name text,
  manager_id uuid not null,
  manager_name text not null
);
alter table public.preset_author_history enable row level security;
revoke all on public.preset_author_history from public, anon, authenticated;

-- Проверяем также прямой UPDATE опубликованного пресета его владельцем.
create function public.guard_board_author() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  changed timestamptz;
begin
  if new.author_id is not distinct from old.author_id then return new; end if;
  if not exists (select from public.profiles where id = auth.uid() and role = 'admin' and is_active) then
    raise exception 'Сменить автора может только администратор' using errcode='42501';
  end if;
  select coalesce(nullif(trim(concat_ws(' ',trim(first_name),trim(last_name))),''),nullif(trim(name),''))
    into new.author_name from public.profiles
    where id = new.author_id and role = 'manager' and is_active for share;
  if new.author_name is null then
    raise exception 'Выберите активного менеджера' using errcode='22023';
  end if;
  insert into public.preset_author_history(code,changed_by,previous_id,previous_name,manager_id,manager_name)
    values(old.short_code,auth.uid(),old.author_id,old.author_name,new.author_id,new.author_name)
    returning changed_at into changed;
  -- В одной транзакции с переназначением, в обычном формате журнала пресета.
  insert into public.events(created_at,user_id,event_type,details)
    values(changed,auth.uid(),'preset_author_changed',jsonb_build_object(
      'presetCode',old.short_code,'preset',new.name,
      'rows',jsonb_build_array(jsonb_build_object('k','Автор',
        'a',coalesce(nullif(trim(old.author_name),''),'Не указан'),'b',new.author_name))));

  return new;
end $$;
revoke all on function public.guard_board_author() from public, anon, authenticated;
create trigger preset_author_change before update on public.preset_links
  for each row execute function public.guard_board_author();

create function public.admin_reassign_preset_author(p_code text, p_expected_author uuid, p_manager uuid)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  result jsonb;
begin
  if not exists (select from public.profiles where id = auth.uid() and role = 'admin' and is_active) then
    raise exception 'Нет доступа' using errcode='42501';
  end if;
  update public.preset_links l set author_id = p_manager
    where l.short_code = p_code and l.author_id = p_expected_author and l.author_id <> p_manager
      and exists (select from public.preset_approvals a where a.code = l.short_code
        and (l.is_public or a.state::text not in ('pending','returned') or a.signed_at is not null or a.lost_at is not null))
    returning jsonb_build_object('author_id',l.author_id,'author_name',l.author_name) into result;
  if result is null then
    raise exception 'Карточка изменилась. Обновите доску' using errcode='P0002';
  end if;
  return result;
end $$;
revoke all on function public.admin_reassign_preset_author(text,uuid,uuid) from public, anon;
grant execute on function public.admin_reassign_preset_author(text,uuid,uuid) to authenticated;
