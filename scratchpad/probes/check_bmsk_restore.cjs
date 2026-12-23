// Offline exercise only. No connection string, cloud credentials or real user data.
const { PGlite } = require('@electric-sql/pglite')
const assert = require('node:assert/strict')
const { createHash } = require('node:crypto')
const hash = bytes => createHash('sha256').update(bytes).digest('hex')

async function main() {
  const source = new PGlite()
  const objects = new Map(['avatars', 'preset-chat', 'preset-photos'].map(bucket =>
    [bucket + '/demo/file', Buffer.from('fixture:' + bucket)]))
  let archive, files, manifest
  try {
    await source.exec(`
      CREATE TABLE presets(id text PRIMARY KEY, state jsonb NOT NULL);
      CREATE TABLE preset_links(short_code text PRIMARY KEY,
        preset_id text REFERENCES presets(id) ON DELETE CASCADE);
      INSERT INTO presets VALUES ('lost','{"total":100}'), ('edited','{"total":200}');
      INSERT INTO preset_links VALUES ('123456','lost');
    `)
    archive = Buffer.from(await (await source.dumpDataDir('gzip')).arrayBuffer())
    files = new Map([...objects].map(([path, data]) => [path, Buffer.from(data)]))
    manifest = [['postgres.gz', hash(archive)], ...[...objects].map(([k,v]) => [k,hash(v)])]
    await source.exec(`DELETE FROM presets WHERE id='lost';
      UPDATE presets SET state='{"total":999}' WHERE id='edited';`)
    assert.deepEqual((await source.query('SELECT state FROM presets')).rows, [{state:{total:999}}])
    objects.clear()
  } finally {
    await source.close()
  }

  function verify(db, storage) {
    assert.equal(hash(db), manifest[0][1], 'bad database copy')
    for (const [k, digest] of manifest.slice(1)) {
      assert.ok(storage.has(k), 'missing object')
      assert.equal(hash(storage.get(k)), digest, 'bad object')
    }
    assert.equal(storage.size, manifest.length - 1)
  }
  assert.throws(() => verify(archive.subarray(1),files), /bad database copy/)
  assert.throws(() => verify(archive,new Map()), /missing object/)
  assert.throws(() => verify(archive,new Map(files).set('avatars/demo/file',Buffer.from('x'))), /bad object/)

  const start = performance.now()
  verify(archive,files)
  const restored = new PGlite({loadDataDir:new Blob([archive])})
  try {
    const target = new Map([...files].map(([path,data]) => [path,Buffer.from(data)]))
    verify(archive,target)
    const result = await restored.query(`
      SELECT id,state,short_code FROM presets LEFT JOIN preset_links ON preset_id=id ORDER BY id`)
    assert.deepEqual(result.rows,[
      {id:'edited',state:{total:200},short_code:null},
      {id:'lost',state:{total:100},short_code:'123456'}
    ])
    console.log('OK: 2 presets, prior total, shared code, 3 files, 3 rejected copies.',
      'Fixture restore (ms):', Math.round(performance.now()-start))
  } finally {
    await restored.close()
  }
}
main().catch(error => {console.error(error.message); process.exitCode=1})
