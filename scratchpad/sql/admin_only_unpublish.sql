-- Публикация и редактирование по прежним правилам. Отзыв — только активному администратору до подписания.
create or replace function public.preset_links_guard()
returns trigger language plpgsql security definer set search_path to 'public'
as $guard$
begin
  if old.is_public and new.is_public is distinct from old.is_public
     and not exists (select 1 from public.profiles
                     where id=auth.uid() and role='admin' and is_active is true) then
    raise exception 'Снять пресет с публикации может только администратор' using errcode='42501';
  end if;
  if old.is_public and new.is_public is distinct from old.is_public
     and exists (select 1 from public.preset_approvals where code=old.short_code and signed_at is not null) then
    raise exception 'Подписанный пресет нельзя снять с публикации' using errcode='42501';
  end if;
  if auth.uid() is null or auth.uid() = old.author_id then
    return new;
  end if;
  if exists (select 1 from public.profiles where id = auth.uid() and role = 'admin') then
    return new;
  end if;
  if new.is_public is distinct from old.is_public
  or new.visibility is distinct from old.visibility
  or new.author_id is distinct from old.author_id
  or new.author_name is distinct from old.author_name
  or new.locked is distinct from old.locked
  or new.short_code is distinct from old.short_code
  or new.preset_id is distinct from old.preset_id then
    raise exception 'Нет прав на изменение чужого пресета' using errcode='42501';
  end if;
  return new;
end;
$guard$;

create or replace function public.admin_unpublish_preset(p_code text)
returns boolean language plpgsql security definer set search_path to 'public'
as $admin$
begin
  if not exists (select 1 from public.profiles where id=auth.uid() and role='admin' and is_active is true) then
    return false;
  end if;
  if exists (select 1 from public.preset_approvals where code=p_code and signed_at is not null) then
    return false;
  end if;
  update public.preset_links set is_public=false, updated_at=now()
  where short_code=p_code and is_public is true;
  return found;
end;
$admin$;

-- Старые сборки не должны предоставлять прежнее право автору.
create or replace function public.retract_preset(p_code text)
returns boolean language sql security definer set search_path to 'public'
as $legacy$ select public.admin_unpublish_preset(p_code) $legacy$;
