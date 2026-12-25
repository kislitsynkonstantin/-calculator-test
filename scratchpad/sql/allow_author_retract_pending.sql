-- Разрешить отзыв своего расчёта до согласования. Остальные ограничения не меняются.
DO $patch$
DECLARE
  ddl text := pg_get_functiondef('public.preset_links_guard()'::regprocedure);
  first_pos int := strpos(ddl, '  -- Пресет, отправленный на согласование');
  last_pos int := strpos(ddl, '  if auth.uid() is null or auth.uid() = old.author_id then');
BEGIN
  IF first_pos = 0 OR last_pos <= first_pos OR strpos(ddl,'where a.code = old.short_code) then')=0 THEN
    RAISE EXCEPTION 'Неожиданная версия preset_links_guard';
  END IF;
  EXECUTE left(ddl,first_pos-1) || $body$  -- Только автор может передумать до согласования. Подписанные остаются защищены.
  if old.is_public and new.is_public is distinct from old.is_public
     and exists (
       select 1 from public.preset_approvals a where a.code = old.short_code
       and (a.signed_at is not null or coalesce(a.state::text,'') not in ('pending','returned')
            or (auth.uid() is not null and auth.uid() is distinct from old.author_id))
     ) then
    raise exception 'Отзыв недоступен: проверьте автора, согласование и подпись договора'
      using errcode = '42501';
  end if;
$body$ || substr(ddl,last_pos);
END
$patch$;
