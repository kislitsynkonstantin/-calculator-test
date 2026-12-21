-- Пропуски хранятся отдельно от расчёта, чтобы обычное сохранение
-- спецификации из другого окна не затёрло их.
begin;
alter table public.preset_links add column check_skipped jsonb
  check (check_skipped is null or jsonb_typeof(check_skipped) = 'array');

create function public.set_preset_check_skip(p_code text, p_key text, p_skip boolean)
returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  row_data public.preset_links%rowtype;
  skipped jsonb;
begin
  if not exists (
    select 1 from public.profiles where id = auth.uid() and is_active
      and role in ('admin', 'editor')
  ) then raise insufficient_privilege; end if;
  if p_key is null or length(p_key) > 4000 or p_key !~ '^[зв]\|[^|]*\|.+$' or p_skip is null
    then raise invalid_parameter_value; end if;

  select * into row_data from public.preset_links
    where short_code = p_code and is_public for update;
  if not found or exists (
    select 1 from public.preset_approvals where code = p_code and signed_at is not null
  ) then raise insufficient_privilege; end if;

  skipped := coalesce(row_data.check_skipped, row_data.spec_state->'checkSkipped', row_data.state->'checkSkipped');
  if jsonb_typeof(skipped) is distinct from 'array' then skipped := '[]'::jsonb; end if;
  if p_skip then
    if not (skipped ? p_key) then skipped := skipped || jsonb_build_array(p_key); end if;
  else
    skipped := skipped - p_key;
  end if;
  update public.preset_links set check_skipped = skipped where short_code = p_code;
  return skipped;
end;
$$;
revoke all on function public.set_preset_check_skip(text,text,boolean) from public, anon;
grant execute on function public.set_preset_check_skip(text,text,boolean) to authenticated;
commit;
