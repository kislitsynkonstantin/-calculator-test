// Local-only PostgreSQL fixture, including direct writes outside the RPC.
const {PGlite} = require('@electric-sql/pglite')
const assert = require('node:assert/strict')
const db = new PGlite()
const id = n => '00000000-0000-0000-0000-00000000000'+n
const login = n => db.exec("set request.jwt.claim.sub='"+id(n)+"'")
const assign = (manager, old=2) => db.query("select admin_reassign_preset_author('123456',$1,$2) as result",[id(old),id(manager)])
async function check(){
  await db.exec(`
    create role authenticated;
    create role anon;
    create schema auth;
    create function auth.uid() returns uuid language sql stable as $$select current_setting('request.jwt.claim.sub')::uuid$$;
    create table profiles(id uuid,role text,is_active boolean,first_name text,last_name text,name text);
    insert into profiles values ('${id(1)}','admin',true,null,null),('${id(2)}','manager',true,null,null),
      ('${id(3)}','manager',true,'Анна','Петрова'),('${id(4)}','manager',false,null,null),('${id(5)}','admin',false,null,null);
    create table preset_links(short_code text primary key,author_id uuid,author_name text,is_public boolean,name text);
    create table events(created_at timestamptz,user_id uuid,event_type text,details jsonb);
    insert into preset_links values ('123456','${id(2)}','Анатолий',true,'Учебный');
    create table preset_approvals(code text,state text,signed_at timestamptz,lost_at timestamptz,sent_by uuid);
    insert into preset_approvals values ('123456','approved',null,null,'${id(2)}');
    grant update,select on preset_links to authenticated;
  `)
  await db.exec(require('node:fs').readFileSync('supabase/migrations/20261226120000_preset_author.sql','utf8'))
  await db.exec('set role authenticated')
  for(const n of [2,5]){
    await login(n)
    await assert.rejects(assign(3),{code:'42501'})
    await assert.rejects(db.exec("update preset_links set author_id='"+id(3)+"'"),{code:'42501'})
  }
  await login(1)
  for(const n of [1,4,6]) await assert.rejects(assign(n),{code:'22023'})
  assert.deepEqual((await assign(3)).rows[0].result,{author_id:id(3),author_name:'Анна Петрова'})
  await assert.rejects(assign(1),{code:'P0002'})
  await assert.rejects(db.exec('delete from preset_author_history'),{code:'42501'})
  await db.exec('reset role')
  assert.deepEqual((await db.query('select previous_id,manager_id,changed_by from preset_author_history')).rows,
    [{previous_id:id(2),manager_id:id(3),changed_by:id(1)}])
  assert.deepEqual((await db.query('select sent_by,state from preset_approvals')).rows,[{sent_by:id(2),state:'approved'}])
  assert.deepEqual((await db.query(`select user_id,event_type,details,created_at=changed_at as same_time
    from events cross join preset_author_history`)).rows, [{
    user_id:id(1),event_type:'preset_author_changed',same_time:true,
    details:{presetCode:'123456',preset:'Учебный',rows:[{k:'Автор',a:'Анатолий',b:'Анна Петрова'}]}
  }])
  console.log('PASS preset author and journal')
}
check().catch(e=>{console.error(e.message,e.where);process.exitCode=1}).finally(()=>db.close())
