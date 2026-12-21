begin;
create function public.rename_shared_preset(p_code text,p_previous text,p_title text)
returns text language plpgsql security definer set search_path = '' as $$
declare
  r public.preset_links%rowtype;
  actor uuid := auth.uid();
  title text := btrim(p_title);
begin
  if actor is null or not exists(select from public.profiles where id=actor and is_active
      and role in ('admin','editor','manager')) then raise insufficient_privilege; end if;
  if title is null or length(title) not between 1 and 120 or title ~ '[[:cntrl:]]'
    or title ~ '^#[0-9]+([[:space:]]|$)' then raise invalid_parameter_value; end if;
  select * into r from public.preset_links where short_code=p_code and is_public for update;
  if not found or exists(select from public.preset_approvals where code=p_code and signed_at is not null)
    then raise insufficient_privilege; end if;
  if r.name is distinct from p_previous then raise serialization_failure; end if;
  title := public.test_contract_title(title,r.requisites->>'contractNumber',r.requisites->>'contractNumber');
  update public.preset_links set name=title,updated_at=clock_timestamp(),
    last_edited_by=actor,last_edited_at=clock_timestamp()
    where short_code=p_code returning name into title;
  update public.presets set name=title,updated_at=clock_timestamp()
    where user_id=r.author_id and id::text=r.preset_id::text and
      regexp_replace(name,'^(#[0-9]+[[:space:]]+)+','') =
      regexp_replace(p_previous,'^(#[0-9]+[[:space:]]+)+','');
  return title;
end $$;
revoke all on function public.rename_shared_preset(text,text,text) from public,anon;
grant execute on function public.rename_shared_preset(text,text,text) to authenticated;
commit;
