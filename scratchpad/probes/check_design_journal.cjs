// NODE_PATH=/tmp/bm-sql-test/node_modules node scratchpad/probes/check_design_journal.cjs
const {PGlite}=require('@electric-sql/pglite');
const {randomUUID}=require('node:crypto');
const {readFileSync}=require('node:fs');
const assert=require('node:assert/strict');
const {setup,id,state}=require('./check_design_shared.cjs');

async function check(db) {
  const {query,as,savePrivate,publish,change}=await setup(db);
  for (const name of ['../sql/design_chat','../../supabase/migrations/20261231094600_design_journal'])
    await db.exec(readFileSync(__dirname+'/'+name+'.sql','utf8'));
  const key='preset_design_1', secret='НЕ_СОХРАНЯТЬ';
  const read=(preset=key,shared=null,before=null)=>query('select * from design_journal($1,$2,$3)',[preset,shared,before]);
  const action=(verb,preset=key,shared=null)=>query('select design_journal_action($1,$2,$3)',[preset,shared,verb]);
  const fail=(promise,code='42501')=>assert.rejects(promise,{code});
  const save=(snapshot,rev,mutation=randomUUID())=>savePrivate({
    p_id:key,p_payload:snapshot,p_revision:rev,p_mutation:mutation,p_owner:id.manager});
  const base={id:key,name:secret,localCode:'123456',savedAt:'2026-12-31',starred:false,designStage:'new',
    signedAt:null,publication:null,state:{...state,contractData:{...state.contractData,cdPlotCoords:secret,cdContractNumKar:'',cdContractNumO:''},totalNum:160000,client:'',design:{
      building:'Дом',area:'64',days:{},selected:[0,1,2,3,4],rateKop:null},
    ppState:{1:{amounts:[80000,40000,40000]}}}};
  await as('manager');
  await fail(action('open'));
  const creation=randomUUID();
  await save(base,0,creation);
  await save(base,0,creation);
  assert.equal((await read()).length,1);
  await fail(query('select * from design_journal_entries'));
  await fail(query('insert into design_journal_entries default values'));
  await fail(query('delete from design_journal_entries'));
  await fail(query('update design_journal_entries set title=$1',[secret]));
  await fail(query("select design_log_details('{}','{}')"));
  await fail(action(secret),'22023');
  await fail(action('save',null,null),'22023');
  const updated=structuredClone(base);
  updated.starred=true;
  updated.name+=secret;
  Object.assign(updated.state,{client:secret,totalNum:210000,contactId:secret,manager:secret,contractNumber:secret,
    cashOrder:{номер:secret,дата:secret},invoice:{byContract:{1:{number:secret,date:secret}}},
    ppState:{1:{amounts:[105000,52500,52500],pcts:[50,25,25]}}});
  Object.assign(updated.state.contractData,{cdEmail:secret,cdPlotCoords:'',cdPassport:secret});
  Object.assign(updated.state.design,{area:'70',days:{ar:23},selected:[0,1,3,4],rateKop:300000,other:secret});
  await save(updated,1);
  await fail(save(base,1),'40001');
  const own=await read();
  assert.equal(own.length,2);
  const latest=own[0];
  assert.deepEqual(Object.keys(latest),['id','created_at','actor_name','title','details']);
  assert.ok(latest.created_at && latest.actor_name==='Имя Пример');
  const info=latest.details.join('\n');
  for(const s of ['160000 → 210000','64 → 70','20 → 23','2500 → 3000','80000 → 105000',
    'Разбрусовка: включено → исключено','ФИО заказчика: заполнено','Серия и номер паспорта: изменено',
    'Координаты участка: очищено','Номер счёта','Дата приходника','Пресет переименован','Добавлен в избранное'])
    assert.ok(info.includes(s),s+' отсутствует в '+info);
  assert.ok(!info.includes(secret));
  const receipt=randomUUID(),count=(await read()).length;
  const retry=user=>query("select design_journal_action($1,null,'open',$2,$3)",[key,receipt,user]);
  await fail(retry(id.editor));
  await retry(id.manager);
  await retry(id.manager);
  assert.equal((await read()).length,count+1);
  for(const verb of ['print','save','export'])await action(verb);
  const shared=await publish({snapshot:updated.state,name:updated.name});
  const pub=()=>read(null,shared.id);
  assert.equal((await pub()).length,1);
  const mirrored={...updated,publication:{id:shared.id,revision:1}};
  await save(mirrored,2);
  assert.equal((await read()).length,7);
  assert.deepEqual(await read(key,shared.id),[]);
  await fail(action('open',key,shared.id),'22023');
  for(const role of ['knowledge','disabled','unknown']){
    await as(role);
    assert.deepEqual(await pub(),[]);
    await fail(action('open',null,shared.id));
  }
  await as('anon');
  await fail(pub());
  await fail(action('open',null,shared.id));
  await db.exec('reset role');
  await query("update profiles set first_name='Другой' where id=$1",[id.specialist]);
  await as('specialist');
  assert.deepEqual(await read(),[]);
  await fail(action('open'));
  await action('open',null,shared.id);
  const msg=randomUUID();
  for(let i=0;i<2;i++)await query('select * from send_design_message($1,$2,$3)',[shared.id,msg,secret]);
  assert.equal((await pub()).length,3);
  assert.equal((await pub())[0].actor_name,'Другой Пример');
  await as('admin');
  await change(shared,'retract');
  assert.deepEqual(await pub(),[]);
  await fail(action('print',null,shared.id));
  await as('manager');
  assert.equal((await pub()).length,4);
  assert.equal((await read())[0].title,'Публикация снята');
  await save(updated,3);
  assert.equal((await read()).length,10);
  const revived=await publish({snapshot:updated.state,name:updated.name});
  const signed=await change(revived,'sign');
  const done=await change(signed,'done');
  const publicSigned={...mirrored,signedAt:String(signed.signed_at),designStage:'active',
    publication:{id:shared.id,revision:signed.revision}};
  publicSigned.state=structuredClone(updated.state);
  delete publicSigned.state.contractData.cdContractNumKar;
  delete publicSigned.state.contractData.cdContractNumO;
  await save(publicSigned,4);
  await save({...publicSigned,designStage:'done',publication:{id:shared.id,revision:done.revision}},5);
  assert.equal((await read()).length,13);
  assert.equal((await pub()).length,7);
  await fail(change(done,'retract'));
  await query("select design_journal_action($1,null,'open') from generate_series(1,51)",[key]);
  const page1=await read(),page2=await read(key,null,page1.at(-1).id);
  assert.equal(page1.length,50);
  assert.equal(page2.length,14);
  const all=page1.concat(page2);
  assert.ok(all.every((r,i)=>Array.isArray(r.details) && (!i || r.id<all[i-1].id)));
  assert.equal((await pub()).length,7);
  // Другой владелец с тем же идентификатором имеет отдельную историю.
  await as('editor');
  const local=(payload,rev)=>savePrivate({p_id:key,p_owner:id.editor,p_mutation:randomUUID(),p_payload:payload,p_revision:rev});
  await local(base,0);
  await local(null,1);
  assert.equal((await read())[0].title,'Пресет удалён');
  await fail(action('open'));
  await local(base,2);
  await local({...base,signedAt:'2026-12-31',designStage:'active'},3);
  assert.equal((await read()).length,4);
  assert.ok(JSON.stringify(await read()).includes('Договор подписан'));
  await db.exec('reset role');
  const [fallback]=await query('select design_log_details($1,$2) as lines',[
    JSON.stringify(base.state),JSON.stringify({...base.state,client:secret,invoice:{additional:secret},
      cashOrder:{выдан:true},ppState:{...base.state.ppState,extra:secret},
      design:{...base.state.design,days:{kr:27,eng:22}}})
  ]);
  for(const line of ['Срок КР и разбрусовки: 25 → 27 раб. дн.','Срок инженерных сетей и электрики: 20 → 22 раб. дн.',
    'Изменены данные счёта','Изменены данные приходника','Изменён план платежей'])
    assert.ok(fallback.lines.includes(line),line);
  const persisted=JSON.stringify(await query('select * from design_journal_entries'));
  assert.ok(!persisted.includes(secret) && !persisted.includes('cdPassport'));
  console.log('OK: Design journal, redaction, lifecycle, private/shared access, signatures, chat, retry, pagination');
}

(async()=>{const db=new PGlite(); try{await check(db);}finally{await db.close();}})()
  .catch(e=>{console.error(e);process.exitCode=1;});
