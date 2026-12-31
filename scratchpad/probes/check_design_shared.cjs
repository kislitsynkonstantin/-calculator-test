// Только локальная БД. NODE_PATH=<путь к node_modules> node scratchpad/probes/check_design_shared.cjs
const { PGlite } = require('@electric-sql/pglite');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const migration = fs.readFileSync(__dirname + '/../sql/design_shared.sql', 'utf8');
const people = ['manager','admin','specialist','editor','disabled','knowledge','unknown'];
const id = Object.fromEntries(people.map((who,i) => [who,'00000000-0000-0000-0000-' + (i+1).toString().padStart(12,'0')]));
const fields = ['cdPhone','cdEmail','cdRegAddress','cdBirthDate','cdPassport','cdPassportDate',
  'cdPassportIssuer','cdPassportCode','cdPlotAddress','cdCadastral'];
const state = {
  tech:'design', totalNum:220000, client:'Учебный клиент', contractNumber:'12345678',
  contractDate:'2026-12-30', design:{building:'Другое',other:'Мастерская'},
  contractData:Object.fromEntries(fields.map(key => [key,'Пример']))
};

async function setup(db) {
  await db.exec(`
    create role anon;
    create role authenticated;
    create schema auth;
    grant usage on schema auth to authenticated;
    create function auth.uid() returns uuid language sql as
      $$select nullif(current_setting('mock.uid',true),'')::uuid$$;
    create table profiles (id uuid primary key,role text,first_name text,last_name text,is_active boolean);
    alter table profiles enable row level security;
    grant select on profiles to authenticated;
    create policy self on profiles for select using (id=auth.uid());
  `);
  for (const role of people.slice(0,-1)) {
    await db.query('insert into profiles values ($1,$2,$3,$4,$5)',
      [id[role], role==='disabled'?'admin':role,'Имя','Пример',role!=='disabled']);
  }
  await db.exec(migration);
  await db.exec(fs.readFileSync(__dirname + '/../../supabase/migrations/20261231094500_design_private.sql', 'utf8'));
  const as = async who => db.exec("reset role; set mock.uid='" + (id[who] || '') +
    "'; set role " + (who === 'anon' ? 'anon' : 'authenticated'));
  const query = async (sql, params=[]) => (await db.query(sql, params)).rows;
  const publish = async ({preset='preset_design_1',code='123456',name='Проект',snapshot=state,
                           rev=0,stage='new',signed=false}={}) =>
    (await query('select * from publish_design_preset($1,$2,$3,$4,$5,$6,$7)',
      [preset,code,name,JSON.stringify(snapshot),rev,stage,signed]))[0];
  const change = async (row, action) =>
    (await query('select * from change_design_preset($1,$2,$3)',[row.id,row.revision,action]))[0];
  const list = () => query('select * from design_shared_presets order by short_code');
  const privateList = ({start=0,end=999}={}) => query(
    'select * from design_private_presets order by preset_id limit $1 offset $2', [end-start+1,start]);
  const savePrivate = async a => (await query('select save_design_private($1,$2,$3,$4,$5) as revision',
    [a.p_id,a.p_payload===null ? null : JSON.stringify(a.p_payload),a.p_revision,a.p_mutation,a.p_owner]))[0].revision;
  return {as,query,publish,change,list,privateList,savePrivate};
}

async function check(db){
  const {as,query,publish,change,list}=await setup(db);
  const fails = (promise,code='42501') => assert.rejects(promise,{code});

  await as('manager');
  const draft = await publish({snapshot:{...state,client:''}});
  assert.equal(draft.revision,1);
  const [card] = await query('select * from design_shared_cards');
  assert.equal(card.contract_ready,false);
  assert(!('contractData' in card.state) && !JSON.stringify(card).includes('cdPassport'));
  await as('disabled');
  assert.equal((await query('select * from design_shared_cards')).length,0);
  await as('manager');
  assert.equal(draft.author_id,id.manager);
  assert.equal(draft.author_name,'Имя Пример');
  assert.equal(draft.signed_at,null);
  for(const action of ['active','sign','done','new']) await fails(change(draft,action),'22023');
  await fails(change(draft,'retract'));
  await fails(publish(),'40001');
  await fails(publish({rev:null}),'22023');
  await fails(publish({preset:'preset_design_2'}),'23505');
  await fails(publish({rev:1,snapshot:{...state,tech:'frame'}}),'23514');
  for(const k of fields) {
    const bad=structuredClone(state);
    delete bad.contractData[k];
    await fails(publish({rev:1,signed:true,snapshot:bad}),'22023');
  }
  for (const patch of [{client:'   '},{contractNumber:null},{contractDate:'\t'},{totalNum:0},
      {design:{building:'Другое',other:''}},{contractData:{...state.contractData,cdEmail:[]}}]) {
    await fails(publish({rev:1,signed:true,snapshot:{...state,...patch}}),'22023');
  }
  const ready=await publish({rev:1,code:'999999'});
  assert.equal(ready.short_code,draft.short_code);
  assert.equal(ready.revision,2);
  await fails(change(draft,'sign'),'40001');
  await fails(change(ready,'active'),'22023');
  await fails(change(ready,'done'),'22023');
  await fails(change(ready,'approve'),'22023');
  await fails(publish({rev:2,stage:'active'}),'22023');

  for(const who of ['anon','unknown','disabled','knowledge']) {
    await as(who);
    if (who==='anon') await fails(list()); else assert.deepEqual(await list(),[]);
    if (who!=='anon') assert.deepEqual(await query('select * from design_shared_cards'),[]);
    await fails(change(ready,'sign'));
    await fails(change(ready,'retract'));
    await fails(publish());
  }
  for(const who of ['manager','admin','editor','specialist']) {
    await as(who);
    assert.deepEqual(await list(),[ready]);
    await fails(query("update design_shared_presets set stage='done'"));
    await fails(query('delete from design_shared_presets'));
    await fails(query('insert into design_shared_presets default values'));
    if (who==='specialist' || who==='editor') {
      for(const action of ['new','active','sign','done','retract']) await fails(change(ready,action));
      await fails(publish({rev:2}),'40001');
    }
  }
  await as('admin');
  const hidden=await change(ready,'retract');
  assert.equal(hidden.is_public,false);
  await fails(change(hidden,'sign'));
  for (const who of ['admin','specialist','manager']) {
    await as(who);
    assert.deepEqual(await list(),[]);
  }
  await fails(publish({rev:2}),'40001');
  const again=await publish();
  assert.equal(again.id,ready.id);
  assert.equal(again.revision,4);
  assert.deepEqual(await list(),[again]);

  const signed=await change(again,'sign');
  assert.equal(signed.signed_by,id.manager);
  assert.ok(signed.signed_at);
  assert.equal(signed.stage,'active');
  assert.deepEqual(await change(signed,'sign'),signed);
  await fails(publish({rev:5,name:'Изменить'}));
  await fails(change(signed,'new'),'22023');
  await as('admin');
  await fails(change(signed,'retract'));
  const done=await change(signed,'done');
  assert.equal(done.stage,'done');
  assert.equal(done.signed_by,id.manager);
  assert.deepEqual(done.signed_at,signed.signed_at);
  assert.deepEqual(done.state,state);
  await fails(change(done,'retract'));
  await fails(change(signed,'active'),'40001');
  await as('manager');
  const active=await change(done,'active');
  assert.deepEqual(active.signed_at,signed.signed_at);
  assert.equal(active.revision,7);
  const legacy=await publish({preset:'preset_design_2',code:'123457',signed:true,
      snapshot:{...state,design:{building:'Дом'}}});
  assert.equal(legacy.stage,'active');
  const finished=await publish({preset:'preset_design_3',code:'123458',signed:true,stage:'done'});
  assert.equal(finished.stage,'done');
  await as('specialist');
  const other=await publish({code:'456789'});
  assert.notEqual(other.id,ready.id);
  assert.equal(other.author_id,id.specialist);
  await as('admin');
  const byAdmin=await change(other,'sign');
  assert.equal(byAdmin.signed_by,id.admin);
  assert.equal(byAdmin.author_id,id.specialist);
  await fails(change(byAdmin,'retract'));
  assert.equal((await list()).length,4);
  console.log('OK: isolated Design publishing, permissions, readiness, revisions, retraction, signature, stages');
}

// Мост только для локальной проверки браузера. Вход принимает действия тестового сценария.
async function browser(db) {
  const {as,query,list,privateList,savePrivate}=await setup(db);
  await db.exec(fs.readFileSync(__dirname + '/../sql/design_chat.sql', 'utf8'));
  await db.exec(fs.readFileSync(__dirname + '/../../supabase/migrations/20261231094600_design_journal.sql', 'utf8'));
  for await(const line of require('node:readline').createInterface({input:process.stdin})){
    const [who,method,a]=JSON.parse(line);
    try{
      assert(people.includes(who));
      await as(who);
      let data;
      if(method==='select') data=await list();
      else if(method==='privateList') data=await privateList(a);
      else if(method==='save_design_private') data=await savePrivate(a);
      else if(method==='design_journal') data=await query(
        'select id::text,created_at,actor_name,title,details from design_journal($1,$2,$3)',[a.p_preset,a.p_shared,a.p_before]);
      else if(method==='design_journal_action') {
        await query('select design_journal_action($1,$2,$3,$4,$5)',[a.p_preset,a.p_shared,a.p_action,a.p_request,a.p_user]);
        data=null;
      }
      else if(method==='cards') data=await query('select * from design_shared_cards');
      else if(method==='chat') {
        const [project]=await query('select id from design_shared_presets where id=$1 and is_public',[a.id]);
        data=project ? {...project,design_preset_messages:await query(
          'select * from design_preset_messages where design_id=$1 order by created_at desc,id desc limit $2 offset $3',[a.id,a.limit,a.offset])} : null;
      }
      else if(method==='send_design_message') data=(await query('select * from send_design_message($1,$2,$3)',
        [a.p_design_id,a.p_id,a.p_body]))[0];
      else if(method==='publish_design_preset') data=(await query('select * from publish_design_preset($1,$2,$3,$4,$5,$6,$7)',
        [a.p_id,a.p_code,a.p_name,JSON.stringify(a.p_state),a.p_revision,a.p_stage,a.p_signed]))[0];
      else if(method==='change_design_preset') data=(await query('select * from change_design_preset($1,$2,$3)',
        [a.p_id,a.p_revision,a.p_action]))[0];
      else throw Error('Unknown command');
      console.log(JSON.stringify({data}));
    }catch(e){console.log(JSON.stringify({error:{code:e.code,message:e.message}}));}
  }
}
module.exports={setup,id,state};
if (require.main === module) (async () => {
  const db = new PGlite();
  try { await (process.argv.includes('--browser')?browser(db):check(db)); } finally { await db.close(); }
})().catch(err => { console.error(err); process.exitCode = 1; });
