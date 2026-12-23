// Local permission test, no live users or database connection.
const { PGlite } = require('@electric-sql/pglite')
const assert = require('node:assert/strict')
const { readFileSync } = require('node:fs')
const sql = readFileSync(require('node:path').resolve(__dirname,
  '../../supabase/migrations/20261223204500_chat_hide_deleted.sql'),'utf8')
const id = n => '00000000-0000-4000-8000-'+String(n).padStart(12,'0')
async function main(){
  const db = new PGlite()
  try {
    await db.exec(`
      create role authenticated;
      create role anon;
      create schema auth;
      create function auth.uid() returns uuid language sql as $$
        select current_setting('test.uid')::uuid
      $$;
      create table profiles(id uuid primary key, role text, is_active boolean);
      create table preset_chat_members(code text, user_id uuid);
      create table preset_approvals(code text, signed_at timestamptz);
      create table preset_messages(id uuid primary key, code text, kind text, author_id uuid,
        created_at timestamptz, deleted_at timestamptz, deleted_by uuid);
      insert into profiles values ('${id(1)}','manager',true), ('${id(2)}','admin',true),
        ('${id(3)}','admin',true), ('${id(4)}','manager',true);
      insert into preset_chat_members select 'A',id from profiles where id!='${id(3)}';
      insert into preset_approvals values('A',null);
      ${sql}
    `)
    for(let i=5;i<=10;i++) await db.query(`insert into preset_messages
      (id,code,kind,author_id,created_at,deleted_at,deleted_by)
      values($1,'A',$2,$3,now()-$4::interval,$5,$3)`,
      [id(i),i===6?'event':'msg',id(1),i===7?'6 minutes':'1 minute',i===5?null:new Date()])
    async function hide(actor,msg,ok=false){
      await db.exec(`set role authenticated; set test.uid='${id(actor)}'`)
      try{
        const q=db.query('select preset_chat_hide_deleted($1) as t',[id(msg)])
        if(ok)assert((await q).rows[0].t)
        else await assert.rejects(q,{code:'42501'})
      } finally {await db.exec('reset role')}
    }
    await hide(2,5); await hide(2,6); await hide(1,7); await hide(3,7)
    await hide(2,7,true); await hide(2,7); await hide(4,8); await hide(1,8,true)
    await db.exec('update preset_approvals set signed_at=now()')
    await hide(1,9); await hide(2,9,true)
    const r=await db.query('select * from preset_messages where placeholder_hidden_at is not null')
    assert.equal(r.rows.length,3)
    for(const m of r.rows)assert(m.deleted_at && m.deleted_by===id(1))
    console.log('OK · author, admin, outsider, signed, time limit, event, repeat, original deletion')
  } finally {await db.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
