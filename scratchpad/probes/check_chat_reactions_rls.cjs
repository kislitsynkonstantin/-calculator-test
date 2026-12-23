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
    await react(alice, 'like')
    await denied(react(alice, 'ok', message, '574573'))
    await denied(db.query('update test_chat_reactions set user_id=$1', [bob]))
    await login(bob)
    assert.deepEqual(await read(), [{user_id:alice, reaction:'like'}])
    await denied(react(alice, 'check'))
    assert.deepEqual((await db.query(
      'update test_chat_reactions set reaction=null returning *')).rows, [])
    await react(bob, 'smile')
    await login(outsider)
    assert.deepEqual(await read(), [])
    await denied(react(outsider, 'check'))
    await denied(react(alice, 'laugh'))
    await login(alice)
    await react(alice, 'right')
    assert.deepEqual(await read(), [{user_id:alice, reaction:'right'}, {user_id:bob, reaction:'smile'}])
    await react(alice, null)
    await denied(db.query('delete from test_chat_reactions'))
    await login(bob)
    assert.deepEqual(await read(), [{user_id:alice, reaction:null}, {user_id:bob, reaction:'smile'}])
    await db.exec('set role anon')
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
