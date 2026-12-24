'use strict'
// Both processes keep their libuv pools live at the measurement barrier.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const { spawn } = require('node:child_process')
const { once } = require('node:events')
const { promisify } = require('node:util')
const { gzip, gunzip } = require('node:zlib')
const { DatabaseSync } = require('node:sqlite')
const { setTimeout: sleep } = require('node:timers/promises')
const root = __dirname + '/'
const path = root + 'sales.db'
const reader = process.argv.includes('reader')
const latePool = process.argv.includes('late-pool')
const total = db => db.prepare('SELECT sum(cents) AS cents FROM sales').get().cents
// A peer can observe a new file before its first write. Publish only after close.
function publish (file, value) {
  fs.writeFileSync(root + file + '.tmp', value)
  fs.renameSync(root + file + '.tmp', root + file)
}
async function waitFor (file) {
  for (let i = 0; i < 1200; ++i) {
    if (fs.existsSync(root + file)) return
    await sleep(100)
  }
  throw Error('timeout waiting for ' + file)
}
async function run () {
  // In the second variant the first async zlib request starts libuv
  // after SQLite has accessed the kernel file buffer mapping.
  if (!latePool) await fs.promises.stat(__filename)
  const db = new DatabaseSync(path)
  if (!reader) {
    db.exec(`CREATE TABLE sales(id INTEGER PRIMARY KEY, cents INTEGER NOT NULL) STRICT;
      WITH RECURSIVE ids(i) AS (VALUES(1) UNION ALL SELECT i+1 FROM ids WHERE i<2048)
      INSERT INTO sales SELECT i, i*5 FROM ids`)
    assert.equal(db.prepare('PRAGMA journal_mode=WAL').get().journal_mode, 'wal')
  }
  const query = 'SELECT id % 64 AS department, sum(cents) AS amount FROM sales GROUP BY 1 ORDER BY 1'
  const data = Buffer.from(JSON.stringify(db.prepare(query).all()))
  const packed = await promisify(gzip)(data)
  console.log('report: compressed', process.pid, packed.length)
  assert.deepEqual(await promisify(gunzip)(packed), data)
  assert.equal(total(db), 10490880)
  if (reader) {
    db.exec('BEGIN')
    assert.equal(total(db), 10490880)
    await fs.promises.writeFile(root + 'snapshot.gz', packed)
    publish('ready', String(process.memoryUsage.rss()))
    await waitFor('commit')
    assert.equal(total(db), 10490880)
    db.exec('COMMIT')
    assert.equal(total(db), 10491005)
    db.close()
    console.log('report: WAL snapshot advanced')
    return
  }
  const child = spawn(process.execPath, [__filename, 'reader', ...process.argv.slice(2)], { stdio: 'inherit' })
  const done = once(child, 'exit')
  await waitFor('ready')
  const other = Number(fs.readFileSync(root + 'ready', 'utf8'))
  const self = process.memoryUsage.rss()
  assert(self > 0 && other > 0)
  console.log('report: RSS bytes', self, other, self + other)
  db.exec('UPDATE sales SET cents=cents+125 WHERE id=1')
  publish('commit', 'ok')
  assert.deepEqual(await done, [0, null])
  assert.deepEqual(await promisify(gunzip)(await fs.promises.readFile(root + 'snapshot.gz')), data)
  assert.equal(total(db), 10491005)
  assert.equal(db.prepare('PRAGMA integrity_check').get().integrity_check, 'ok')
  db.close()
  console.log('report: verified 2048 sales and gzip archive')
}
run().catch(e => { console.error(e); process.exit(1) })
