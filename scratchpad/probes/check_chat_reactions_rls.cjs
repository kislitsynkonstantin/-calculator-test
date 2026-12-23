// Offline only. Run with node scratchpad/probes/check_chat_reactions_rls.cjs
// and @electric-sql/pglite installed locally or available via NODE_PATH.
const { PGlite } = require('@electric-sql/pglite')
const assert = require('node:assert/strict')
const { readFileSync } = require('node:fs')
const { resolve } = require('node:path')

const migration = readFileSync(resolve(__dirname,
  '../../supabase/migrations/20261223203000_test_chat_reactions.sql'), 'utf8')
const [alice, bob, outsider, message, deleted, event] = [1,2,3,4,5,6].map(n =>
  '00000000-0000-4000-8000-00000000000' + n)

async function main() {
  const db = new PGlite()
  try {
    await db.exec(`
      create role authenticated;
      create role anon;
      create publication supabase_realtime;
      create schema auth;
      create table auth.users(id uuid primary key);
      insert into auth.users values ('${alice}'), ('${bob}'), ('${outsider}');
      create function auth.uid() returns uuid language sql stable as
        $$ select current_setting('request.jwt.claim.sub', true)::uuid $$;
      grant usage on schema auth to authenticated;
      create table preset_messages(id uuid primary key, code text, kind text, deleted_at timestamptz);
      insert into preset_messages values
        ('${message}', '975487', 'msg', null),
        ('${deleted}', '975487', 'msg', now()),
        ('${event}', '975487', 'event', null);
      alter table preset_messages enable row level security;
      grant select on preset_messages to authenticated;
      create policy member_read on preset_messages for select to authenticated
        using (code='975487' and auth.uid() in ('${alice}', '${bob}'));
    `)
    await db.exec(migration)
    const expansion = readFileSync(resolve(__dirname,
      '../../supabase/migrations/20261223213000_test_chat_reactions_fluent.sql'), 'utf8')
    await db.exec(expansion)
    const login = async user => {
      await db.exec('set role authenticated')
      await db.query("select set_config('request.jwt.claim.sub', $1, false)", [user])
      assert.deepEqual((await db.query('select current_user, auth.uid()')).rows,
        [{current_user:'authenticated', uid:user}])
    }
    const read = async () => (await db.query(
      'select user_id, reaction from test_chat_reactions order by user_id')).rows
    const react = async (user, reaction, id = message, code = '975487') => {
      const result = await db.query(`
        insert into test_chat_reactions(message_id,user_id,code,reaction) values ($1,$2,$3,$4)
        on conflict (message_id,user_id) do update set reaction=excluded.reaction,code=excluded.code
        returning message_id,user_id,code,reaction`, [id,user,code,reaction])
      assert.deepEqual(result.rows, [{message_id:id,user_id:user,code,reaction}])
    }
    const denied = promise => assert.rejects(promise, {code:'42501'})
    await login(alice)
    await denied(react(bob, 'like'))
    await denied(react(alice, 'like', message, '574573'))
    await denied(react(alice, 'like', deleted))
    await denied(react(alice, 'like', event))
    await assert.rejects(react(alice, 'bad'), {code:'23514'})
    const ids = [...expansion.matchAll(/'([^']+)'/g)].map(m=>m[1])
    assert.equal(new Set(ids).size,121)
    for (const id of ids) await react(alice,id)
    for (const id of ['😘','💋']) await assert.rejects(react(alice,id), {code:'23514'})
    await react(alice, 'like')
    await db.exec('reset role')
    await db.exec(readFileSync(resolve(__dirname,
      '../../supabase/migrations/20261223220000_test_chat_three_reactions.sql'), 'utf8'))
    const choose = async (icon,add=true,id=message,code='975487') =>
      (await db.query('select public.test_set_chat_reaction($1,$2,$3,$4) as ids',
        [id,code,icon,add])).rows[0].ids
    await login(alice)
    await choose('laugh')
    await choose('❤️')
    await db.exec('reset role')
    await db.exec(readFileSync(resolve(__dirname,
      '../../supabase/migrations/20261223223000_test_work_reactions.sql'), 'utf8'))
    await db.exec(readFileSync(resolve(__dirname,
      '../../supabase/migrations/20261224003500_test_bmsk_reaction.sql'), 'utf8'))
    const allowed = (await db.query('select public.test_work_reactions() as ids')).rows[0].ids
    const source = readFileSync(resolve(__dirname,'../../index.html'),'utf8')
    const client = JSON.parse(source.split('const ЧАТ_РЕАКЦИИ = ')[1].split(';')[0])
    assert.equal(new Set(allowed).size,31)
    assert.deepEqual(allowed,client.map(r=>r[0]))
    await login(alice)
    for(const id of ids.filter(id=>!allowed.includes(id)))
      await assert.rejects(choose(id),{code:'23514'})
    assert.deepEqual(await choose('ok'), ['like','ok'])
    assert.deepEqual(await choose('bmsk'), ['like','ok','bmsk'])
    assert.deepEqual(await choose('ok',false), ['like','bmsk'])
    assert.deepEqual(await choose('ok'), ['like','bmsk','ok'])
    assert.deepEqual(await choose('bmsk',false), ['like','ok'])
    assert.deepEqual(await choose('📷'), ['like','ok','📷'])
    assert.deepEqual(await choose('ok'), ['like','ok','📷'])
    assert.deepEqual(await choose('right'), ['ok','📷','right'])
    assert.deepEqual(await choose('📷',false), ['ok','right'])
    assert.deepEqual(await choose('📷'), ['ok','right','📷'])
    assert.deepEqual(await choose('like'), ['right','📷','like'])
    await assert.rejects(choose('bad'), {code:'23514'})
    for (const bad of [['ok','right','check'], ['like'], ['ok','ok'], ['bad'], [null]])
      await assert.rejects(db.query('update test_chat_reactions set earlier=$1',[bad]), {code:'23514'})
    await denied(choose('ok',true,deleted))
    await denied(choose('ok',true,message,'574573'))
    await login(bob)
    assert.deepEqual(await choose('like'), ['like'])
    assert.deepEqual(await choose('ok'), ['like','ok'])
    assert.deepEqual(await choose('❓'), ['like','ok','❓'])
    await login(alice)
    assert.deepEqual(await choose('right',false), ['📷','like'])
    assert.deepEqual(await choose('like',false), ['📷'])
    assert.deepEqual(await choose('📷',false), [])
    assert.deepEqual(await choose('like'), ['like'])
    await denied(react(alice, 'ok', message, '574573'))
    await denied(db.query('update test_chat_reactions set user_id=$1', [bob]))
    await login(bob)
    assert.deepEqual(await read(), [{user_id:alice, reaction:'like'}, {user_id:bob, reaction:'❓'}])
    await denied(react(alice, 'check'))
    assert.deepEqual((await db.query(
      'update test_chat_reactions set reaction=null where user_id=$1 returning *',[alice])).rows, [])
    await react(bob, '❓')
    await login(outsider)
    assert.deepEqual(await read(), [])
    await denied(choose('ok'))
    await denied(react(outsider, 'check'))
    await denied(react(alice, 'ok'))
    await login(alice)
    await react(alice, 'right')
    assert.deepEqual(await read(), [{user_id:alice, reaction:'right'}, {user_id:bob, reaction:'❓'}])
    await react(alice, null)
    await denied(db.query('delete from test_chat_reactions'))
    await login(bob)
    assert.deepEqual(await read(), [{user_id:alice, reaction:null}, {user_id:bob, reaction:'❓'}])
    await db.exec('set role anon')
    await denied(choose('ok'))
    await denied(read())
    await db.exec('reset role')
    await db.query('update preset_messages set deleted_at=now() where id=$1', [message])
    await login(bob)
    assert.deepEqual(await read(), [])
    await denied(react(bob, 'ok'))
    console.log('PASS: migration, two members, outsider, anonymous, wrong code, spoofing, deleted/event, invalid reaction, replace and clear.')
  } finally {
    await db.close()
  }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
