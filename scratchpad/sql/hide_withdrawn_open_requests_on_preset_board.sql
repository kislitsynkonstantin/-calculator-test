-- Доска не показывает незавершённые заявки после отзыва публикации.
-- Согласования, подписанные договоры, архив и переписка не меняются.
do $patch$
declare
  ddl text := pg_get_functiondef('public.preset_board()'::regprocedure);
  marker text := '   order by a.sent_at desc';
  predicate text := $filter$   where not (l.is_public is false
              and coalesce(a.state::text,'') in ('pending','returned')
              and a.signed_at is null and a.lost_at is null)
$filter$;
  board_sql text;
  different boolean;
begin
  if strpos(ddl,predicate)>0 then return; end if;
  if strpos(ddl,marker)=0 or strpos(ddl,'left join public.preset_links l on l.short_code = a.code')=0 then
    raise exception 'Проверить структуру запроса preset_board';
  end if;
  execute replace(ddl,marker,predicate||marker);
  board_sql := split_part(split_part((select prosrc from pg_proc where oid='public.preset_board()'::regprocedure),'return query',2),';',1);
  execute 'select exists(select 1 from ('||board_sql||') b join public.preset_links l on l.short_code=b.code
    where l.is_public is false and b.state in (''pending'',''returned'') and b.signed_at is null and b.lost_at is null)' into different;
  if different then raise exception 'На доске остались отозванные заявки'; end if;
end $patch$;
