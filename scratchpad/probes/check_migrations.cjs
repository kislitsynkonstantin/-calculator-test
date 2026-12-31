// Run from the repository root. Never connects to a live database.
const { PGlite } = require('@electric-sql/pglite')
const { readdirSync, readFileSync } = require('node:fs')
const { execFileSync } = require('node:child_process')
const assert = require('node:assert/strict')
const dir = 'supabase/migrations'
const names = readdirSync(dir).sort()
assert(names.length, 'Missing migrations')
const base = process.argv[2]
if (base) {
  assert(/^[0-9a-f]{40}$/.test(base), 'Expected a Git commit')
  const old = execFileSync('git', ['ls-tree', '--name-only', base + ':' + dir], {encoding:'utf8'}).trim().split('\n')
  assert.deepEqual(names.slice(0, old.length), old, 'Append new migrations after existing files')
  for (const name of old) {
    const previous = execFileSync('git', ['show', base + ':' + dir + '/' + name], {maxBuffer: 16777216})
    assert(previous.equals(readFileSync(dir + '/' + name)), 'Published migration changed: ' + name)
  }
}

async function main() {
  const db = new PGlite()
  try {
    // Only model objects needed to apply this repository's SQL changes.
    await db.exec(`
      create role authenticated;
      create role anon;
      create publication supabase_realtime;
      create schema auth;
      create table auth.users(id uuid primary key);
      create function auth.uid() returns uuid language sql stable as
        $$ select current_setting('request.jwt.claim.sub', true)::uuid $$;
      create table public.preset_links(short_code text primary key);
      create table public.preset_messages(id uuid primary key, code text, kind text, deleted_at timestamptz);
    `)
    // The shared Design board and chat predate the private preset migrations.
    await db.exec('create table profiles(id uuid primary key,role text,first_name text,last_name text,is_active boolean)')
    for (const file of ['design_shared','design_chat']) {
      await db.exec(readFileSync('scratchpad/sql/' + file + '.sql', 'utf8'))
    }
    let last = ''
    for (const name of names) {
      assert(/^\d{14}_[a-z][a-z0-9_]*\.sql$/.test(name), 'Invalid migration name: ' + name)
      const version = name.slice(0,14)
      assert(version > last, 'Duplicate version: ' + version)
      last = version
      const sql = readFileSync(dir + '/' + name, 'utf8')
      assert(sql.trim(), 'Empty migration: ' + name)
      console.log('Applying', name)
      await db.exec(sql)
    }
    console.log('PASS:', names.length, 'migrations')
  } finally { await db.close() }
}
main().catch(error => { console.error(error.message); process.exitCode = 1 })
