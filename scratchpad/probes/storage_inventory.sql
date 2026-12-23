-- Read-only. Return one digest per calculator bucket; never expose names or URLs.
with objects as (
  select bucket_id, (metadata->>'size')::bigint as bytes,
    encode(sha256(convert_to(name,'UTF8')),'hex') as object_id,
    trim(both '"' from metadata->>'eTag') as tag
  from storage.objects where bucket_id in ('avatars','preset-chat','preset-photos')
)
select bucket_id, count(*) as files, sum(bytes)::bigint as bytes,
  count(*) filter (where bytes is null or tag is null or tag !~ '^[0-9a-f]{32}$') as unsupported,
  encode(sha256(convert_to(string_agg(object_id||':'||bytes||':'||tag, E'\n'
    order by object_id collate "C"),'UTF8')),'hex') as digest
from objects group by bucket_id order by bucket_id;
