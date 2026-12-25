const {PGlite}=require('@electric-sql/pglite');
const assert=require('node:assert/strict');
const fs=require('node:fs');
(async()=>{
 const db=new PGlite();
 await db.exec(`
 create schema auth;
 create function auth.uid() returns text language sql as $$select current_setting('mock.uid',true)$$;
 create table preset_approvals(code text primary key,signed_at timestamptz);
 insert into preset_approvals values ('111111',now()),('222222',null);
 create table profiles(id text,role text,is_active boolean);
 insert into profiles values ('a','admin',true),('b','manager',true),('c','editor',true),('d','admin',false);
 create table preset_links(short_code text,author_id text,is_public boolean,locked boolean,updated_at timestamptz,visibility text,author_name text,preset_id text);
 insert into preset_links(short_code,author_id,is_public,locked) values ('111111','b',true,true),('222222','a',true,false);
 `);
 await db.exec(fs.readFileSync(__dirname+'/../sql/admin_only_unpublish.sql','utf8'));
 await db.exec('create trigger preset_links_guard before update on preset_links for each row execute function public.preset_links_guard()');
 const call=async (fn,code)=>(await db.query('select '+fn+'($1) as ok',[code])).rows[0].ok;
 for(const id of ['b','c','d','unknown']){
  await db.exec("set mock.uid='"+id+"'");
  for(const fn of ['admin_unpublish_preset','retract_preset'])assert.equal(await call(fn,'111111'),false);
  await assert.rejects(db.exec("update preset_links set is_public=false where short_code='111111'"),e=>e.code==='42501');
 }
 await db.exec("set mock.uid='a'");
 for(const fn of ['admin_unpublish_preset','retract_preset'])assert.equal(await call(fn,'111111'),false);
 await assert.rejects(db.exec("update preset_links set is_public=false where short_code='111111'"),e=>e.code==='42501');
 assert.equal((await db.query("select is_public from preset_links where short_code='111111'")).rows[0].is_public,true);
 await db.exec("update preset_approvals set signed_at=null where code='111111'");
 assert.equal(await call('admin_unpublish_preset','111111'),true);
 assert.equal(await call('admin_unpublish_preset','111111'),false);
 assert.equal(await call('retract_preset','222222'),true);
 assert.deepEqual((await db.query("select short_code,is_public,author_id,locked from preset_links order by short_code")).rows,[
 {short_code:'111111',is_public:false,author_id:'b',locked:true},{short_code:'222222',is_public:false,author_id:'a',locked:false}]);
 await db.close(); console.log('OK admin, owner, editor, disabled, unknown, legacy RPC, direct update, lock');
})().catch(e=>{console.error(e.message);process.exitCode=1});
