// Локально: NODE_PATH=/tmp/bm-sql-test/node_modules node scratchpad/probes/check_design_chat.cjs
const {PGlite} = require('@electric-sql/pglite');
const {randomUUID} = require('node:crypto');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const migration = name => fs.readFileSync(__dirname + '/../sql/' + name + '.sql', 'utf8');
const allowed = ['admin', 'editor', 'manager', 'specialist'];
const users = Object.fromEntries([...allowed, 'disabled', 'knowledge', 'unknown'].map(role => [role,randomUUID()]));

async function check(db) {
  const query = async (sql, params=[]) => (await db.query(sql,params)).rows;
  const as = role => db.exec("reset role; set mock.uid='" + (users[role] || '') +
    "'; set role " + (role === 'anon' ? 'anon' : 'authenticated'));
  const reject = (promise, code='42501') => assert.rejects(promise, {code});
  await db.exec(`
    create role anon;
    create role authenticated;
    create schema auth;
    grant usage on schema auth to authenticated;
    create function auth.uid() returns uuid language sql as
      $$ select nullif(current_setting('mock.uid',true),'')::uuid $$;
    create table profiles (id uuid primary key,role text,first_name text,last_name text,is_active boolean);
    alter table profiles enable row level security;
    grant select on profiles to authenticated;
    create policy self on profiles for select using (id=auth.uid());
    create table preset_messages (short_code text, body text);
    insert into preset_messages values ('123456','Другой чат');
    alter default privileges grant all on tables to authenticated, anon;
    alter default privileges grant execute on functions to authenticated, anon;
  `);
  for (const role of [...allowed,'disabled','knowledge']) {
    await query('insert into profiles values ($1,$2,$3,$4,$5)',
      [users[role],role==='disabled'?'admin':role,'  Имя  ',role,role!=='disabled']);
  }
  await db.exec(migration('design_shared'));
  await db.exec(migration('design_chat'));
  const send = async (design, id, text) =>
    (await query('select * from send_design_message($1,$2,$3)', [design,id,text]))[0];
  const list = design => query('select * from design_preset_messages where design_id=$1 order by created_at,id',[design]);
  const publish = async (code,signed) => {
    const required = ['cdPhone','cdEmail','cdRegAddress','cdBirthDate','cdPassport','cdPassportDate',
      'cdPassportIssuer','cdPassportCode','cdPlotAddress','cdCadastral'];
    const state = {tech:'design',design:{building:'Дом'},totalNum:1,client:signed?'Пример':'',
      contractNumber:'1',contractDate:'2026-12-30',contractData:Object.fromEntries(required.map(k=>[k,'Пример']))};
    return (await query("select * from publish_design_preset($1,$2,'Проект',$3,0,'new',$4)",
      ['preset_'+code,code,JSON.stringify(state),signed]))[0];
  };
  const retract = row => query("select * from change_design_preset($1,$2,'retract')",[row.id,row.revision]);
  await as('manager');
  const draft = await publish('123456',false);
  const signed = await publish('654321',true);
  const id = randomUUID();
  const text = 'Первая строка\nВторая строка';
  const initial = await send(draft.id,id,' \n'+text+'\r\t\u00a0');
  assert.equal(initial.id,id);
  assert.equal(initial.design_id,draft.id);
  assert.equal(initial.author_id,users.manager);
  assert.equal(initial.author_name,'Имя manager');
  assert.equal(initial.body,text);
  assert.ok(initial.created_at);
  assert.deepEqual(await send(draft.id,id,text),initial);
  await reject(send(draft.id,id,'Замена'),'22023');
  await reject(send(signed.id,id,text),'22023');
  await reject(send(randomUUID(),randomUUID(),text));
  await reject(send(null,randomUUID(),text));
  await reject(send(draft.id,null,text),'22023');
  for (const bad of [null,'','  \t\n\r\u00a0\ufeff','я'.repeat(4001)])
    await reject(send(draft.id,randomUUID(),bad),'22023');
  assert.deepEqual(await list(draft.id),[initial]);
  assert.deepEqual(await list(signed.id),[]);
  const long = 'я'.repeat(4000);
  assert.equal((await send(signed.id,randomUUID(),' '+long+' ')).body,long);

  for (const role of allowed) {
    await as(role);
    if (role!=='manager') await reject(send(draft.id,id,text),'22023');
    const row = await send(signed.id,randomUUID(),role);
    assert.equal(row.author_id,users[role]);
    assert.equal(row.author_name,'Имя '+role);
    assert.deepEqual(await list(draft.id),[initial]);
    assert.ok((await list(signed.id)).some(m=>m.id===row.id));
    await reject(query('insert into design_preset_messages (id,design_id,author_id,author_name,body) values ($1,$2,$3,$4,$5)',
      [randomUUID(),draft.id,users.admin,'Администратор','Подмена']));
    await reject(query("update design_preset_messages set body='Подмена'"));
    await reject(query('delete from design_preset_messages'));
    await reject(query('truncate design_preset_messages'));
  }
  for (const role of ['knowledge','disabled','unknown','no-session','anon']) {
    await as(role);
    if (role==='anon') await reject(list(draft.id));
    else assert.deepEqual(await query('select * from design_preset_messages'),[]);
    await reject(send(draft.id,randomUUID(),text));
    await reject(send(signed.id,randomUUID(),text));
  }
  await as('admin');
  await reject(retract(signed));
  await retract(draft);
  for (const role of allowed) {
    await as(role);
    assert.deepEqual(await list(draft.id),[]);
    await reject(send(draft.id,id,text));
    await reject(send(draft.id,randomUUID(),text));
    assert.equal((await list(signed.id)).length,5);
  }
  await as('manager');
  assert.equal((await publish('123456',false)).id,draft.id);
  assert.deepEqual(await list(draft.id),[initial]);
  assert.deepEqual(await send(draft.id,id,text),initial);
  await db.exec('reset role');
  await query("update profiles set role='knowledge' where id=$1",[users.manager]);
  await as('manager');
  assert.deepEqual(await list(draft.id),[]);
  await reject(send(draft.id,id,text));
  await db.exec('reset role');
  assert.deepEqual(await query('select * from preset_messages'),[{short_code:'123456',body:'Другой чат'}]);
  console.log('OK: Design chat RLS, roles, immutable sender, retries, length, signed and retracted projects, isolation');
}

(async () => {
  const db = new PGlite();
  try { await check(db); } finally { await db.close(); }
})().catch(err => {console.error(err);process.exitCode=1;});
