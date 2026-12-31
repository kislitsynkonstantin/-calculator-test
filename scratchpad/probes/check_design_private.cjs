// Локально: NODE_PATH=/tmp/bm-sql-test/node_modules node scratchpad/probes/check_design_private.cjs
const {PGlite} = require('@electric-sql/pglite');
const assert = require('node:assert/strict');
const {randomUUID} = require('node:crypto');
const {setup,id,state} = require('./check_design_shared.cjs');

async function check(db) {
  // Правила по умолчанию намеренно широкие, проверяем отзыв прав миграцией.
  await db.exec(`
    create table presets (id text primary key, state jsonb);
    insert into presets values ('preset_design_1','{"tech":"frame"}');
    alter default privileges grant all on tables to public;
    alter default privileges grant execute on functions to public;
  `);
  const {as:login,query,privateList,savePrivate,list,publish,change}=await setup(db);
  let owner;
  const as=async role=>{await login(role); owner=id[role] || null;};
  const savedAt='2026-12-30T12:00:00.000Z';
  const draft={
    id:'preset_design_1',localCode:'123456',name:'Учебный проект',savedAt,
    starred:false,publication:null,designStage:'new',signedAt:null,
    state:{...state,client:'',savedAt,contactId:randomUUID(),totalNum:160000,
      design:{building:'Дом',area:'64',selected:[0,1,2,3,4],rateKop:null,days:{ar:18}},
      contractData:{...state.contractData,cdContractNumKar:'',cdContractNumO:''},
      contractsConfig:[{id:1,code:'ПР'}],ppState:{1:{amounts:[80000,40000,40000]}},
      paymentOverride:{mode:'cash'},cashOrder:{номер:'817'},invoice:{byContract:{1:{number:'123'}}}}
  };
  const save=(payload,revision=0,mutation=randomUUID(),key=draft.id) =>
    savePrivate({p_id:key,p_payload:payload,p_revision:revision,p_mutation:mutation,p_owner:owner});
  const fail=(promise,code='42501')=>assert.rejects(promise,{code});
  await as('manager');
  await fail(save(draft,1),'40001');
  for(const invalid of [
    {},[],{...draft,id:'preset_other'},{...draft,name:' '},{...draft,localCode:'abc'},
    {...draft,signedAt:''},{...draft,state:{tech:'design'}},
    {...draft,state:{...draft.state,tech:'frame'}}
  ])await fail(save(invalid),'22023');
  await fail(save(draft,-1),'22023');
  await fail(save(draft,null),'22023');
  await fail(save(draft,0,null),'22023');
  await fail(save(null,0,randomUUID(),'other'),'22023');
  assert.deepEqual(await privateList(),[]);

  const pending={p_id:draft.id,p_payload:draft,p_revision:0,p_mutation:randomUUID(),p_owner:id.manager};
  await fail(savePrivate({...pending,p_owner:null}));
  await as('admin');
  await fail(savePrivate(pending)); // Смена аккаунта между подготовкой снимка и отправкой.
  assert.deepEqual(await privateList(),[]);
  await as('manager');
  const create=randomUUID();
  assert.equal(await save(draft,0,create),1);
  const [first]=await privateList();
  assert.deepEqual(first.payload,draft);
  assert.equal(first.owner_id,id.manager);
  assert.equal(first.preset_id,draft.id);
  assert.equal(first.mutation_id,create);
  assert.ok(first.updated_at);
  assert.equal(await save(draft,0,create),1);
  assert.deepEqual(await privateList(),[first]);
  await fail(save({...draft,starred:true},0,create),'40001');
  await fail(save(draft,0),'40001');
  assert.deepEqual(await list(),[]);

  // Другой сотрудник, даже администратор, не видит первую запись. Пара
  // (владелец, идентификатор) позволяет использовать один и тот же ключ.
  for(const role of ['admin','editor','specialist']){
    await as(role);
    assert.deepEqual(await privateList(),[]);
    await fail(save(null,1),'40001');
    assert.equal(await save({...draft,name:role},0,create),1);
    const [own]=await privateList();
    assert.equal(own.owner_id,id[role]);
    assert.equal(own.payload.name,role);
    await fail(query('update design_private_presets set payload=null'));
    await fail(query('delete from design_private_presets'));
    await fail(query('insert into design_private_presets default values'));
    await fail(query('truncate design_private_presets'));
  }
  for(const role of ['knowledge','disabled','unknown','no-session','anon']){
    await as(role);
    if(role==='anon')await fail(privateList());
    else assert.deepEqual(await privateList(),[]);
    await fail(save(draft));
    await fail(save(null,1));
  }

  await as('manager');
  assert.deepEqual(await privateList(),[first]);
  const edit=randomUUID();
  const revised=structuredClone(draft);
  revised.name='Названный проект';
  revised.state.client='Учебный заказчик';
  revised.state.design.rateKop=300000;
  revised.state.totalNum=192000;
  revised.state.ppState[1].amounts=[96000,48000,48000];
  revised.state.invoice.byContract[1].number='124';
  revised.state.cashOrder.номер='818';
  revised.state.contractData.cdPlotAddress='Новый учебный участок';
  assert.equal(await save(revised,1,edit),2);
  assert.equal(await save(revised,1,edit),2);
  await fail(save(draft,1),'40001');
  await fail(save(draft,0,create),'40001');
  await fail(save(null,1),'40001');
  assert.deepEqual((await privateList())[0].payload,revised);
  const deletion=randomUUID();
  assert.equal(await save(null,2,deletion),3);
  assert.equal(await save(null,2,deletion),3);
  assert.equal((await privateList())[0].payload,null);
  await fail(save(draft,2),'40001');
  await fail(save(draft,0),'40001');
  assert.equal(await save(null,0,randomUUID(),'preset_design_2'),1);
  assert.deepEqual((await privateList({start:1,end:1})).map(r=>r.preset_id),['preset_design_2']);
  assert.deepEqual(await privateList({start:2,end:3}),[]);

  // Подписание в личном разделе и последующая публикация — независимые записи.
  const signed={...revised,signedAt:savedAt,designStage:'active'};
  assert.equal(await save(signed,3),4);
  assert.deepEqual(await list(),[]);
  await fail(save(null,4));
  await fail(save(revised,4));
  await fail(save({...signed,name:'Подмена'},4));
  await fail(save({...signed,state:{...signed.state,totalNum:1}},4));
  const starred={...signed,starred:true,designStage:'done'};
  assert.equal(await save(starred,4),5);
  const shared=await publish({preset:starred.id,name:starred.name,code:'777888',signed:true,
    snapshot:{...starred.state,contactId:null},stage:'done'});
  assert.deepEqual((await privateList())[0].payload,starred);
  const linked={...starred,localCode:shared.short_code,signedAt:shared.signed_at.toISOString(),
    publication:{id:shared.id,revision:shared.revision,name:shared.name,savedAt}};
  assert.equal(await save(linked,5),6);
  await fail(save(null,6));
  await fail(save({...linked,state:{...linked.state,contactId:null}},6));
  assert.deepEqual((await privateList())[0].payload,linked);
  assert.deepEqual(await list(),[shared]);
  await as('admin');
  await fail(change(shared,'retract'));
  assert.deepEqual(await list(),[shared]);

  await db.exec('reset role');
  assert.deepEqual(await query('select * from presets'),[{id:draft.id,state:{tech:'frame'}}]);
  await query("update profiles set role='knowledge' where id=$1",[id.manager]);
  await as('manager');
  assert.deepEqual(await privateList(),[]);
  await fail(save(linked,6));
  console.log('OK: private Design snapshots, roles, owner isolation, revisions, retries, tombstones, signing, publication');
}

(async () => {
  const db=new PGlite();
  try {await check(db);} finally {await db.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
