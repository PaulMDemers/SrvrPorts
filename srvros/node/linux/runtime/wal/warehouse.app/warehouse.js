'use strict'

// Each object occupies one 64 KiB leaf page. A reader keeps the previous
// generation available while the publisher replaces the entire catalogue.
const assert = require('node:assert/strict')
const { DatabaseSync } = require('node:sqlite')
const { spawn } = require('node:child_process')
const http = require('node:http')
const fs = require('node:fs')
const path = __dirname + '/warehouse.db'
const mapped = process.argv.includes('mapped')
const role = process.argv[2]
const count = 17408
const ram = 1024 ** 3
const db = new DatabaseSync(path, { timeout: 0 })
db.exec('PRAGMA page_size=65536; PRAGMA cache_size=-4096; PRAGMA synchronous=FULL; PRAGMA wal_autocheckpoint=0')
function enableMapping (conn) {
  if (mapped) conn.exec('PRAGMA mmap_size=1500000000')
}
function checkMapping (conn, label, minimum) {
  if (!mapped) return
  const stats = Object.values(conn.prepare('PRAGMA srvros_mmap').get())[0]
  const [bytes, fetches] = stats.split(' ').map(Number)
  console.log(label, 'mapped bytes', bytes, 'fetches', fetches)
  assert.ok(bytes > ram && fetches >= minimum)
}
const checkpoint = () => db.prepare('PRAGMA wal_checkpoint(TRUNCATE)').get().busy
function sample (conn, generation, reviewed) {
  const q = conn.prepare('SELECT generation,reviewed,length(payload) AS n,substr(payload,1,8) AS tag FROM objects WHERE id=?')
  for (const id of [1, 257, 8192, 16111, count]) {
    const r = q.get(id)
    assert.deepEqual([r.generation, r.reviewed, r.n, Buffer.from(r.tag).toString()],
      [generation, id === count ? reviewed : 0, 60000, String(generation * 100000 + id).padStart(8, '0')])
  }
}
function serve (name, handlers) {
  http.createServer((req, res) => {
    res.setHeader('Connection', 'close')
    if (req.method !== 'POST' || !Object.hasOwn(handlers, req.url)) return res.writeHead(404).end()
    handlers[req.url](res)
  }).listen(0, '0.0.0.0', function () { console.log(name, this.address().port) })
}

if (role === 'recover') {
  sample(db, 1, 1)
  console.log('recovered both warehouse commits')
  assert.equal(checkpoint(), 0)
  console.log('warehouse checkpoint complete')
  db.close()
  const audit = new DatabaseSync(path, { readOnly: true })
  enableMapping(audit)
  sample(audit, 1, 1)
  assert.equal(audit.prepare('PRAGMA integrity_check').get().integrity_check, 'ok')
  const row = audit.prepare('SELECT count(*) AS n,sum(generation) AS g,sum(reviewed) AS r FROM objects').get()
  assert.deepEqual([row.n, row.g, row.r], [count, count, 1])
  checkMapping(audit, 'audit', count)
  audit.close()
  console.log('warehouse verified 17408 objects read-only')
} else if (role === 'reader') {
  enableMapping(db)
  db.exec('BEGIN')
  sample(db, 0, 0)
  checkMapping(db, 'reviewer', 1)
  serve('reviewer ready', {
    '/contend' (res) {
      assert.throws(() => db.exec('UPDATE objects SET reviewed=1 WHERE id=1'), e => (e.errcode & 255) === 5)
      res.end('busy')
    },
    '/review' (res) {
      sample(db, 0, 0)
      db.exec('COMMIT')
      sample(db, 1, 0)
      db.exec('BEGIN IMMEDIATE; UPDATE objects SET reviewed=1 WHERE id=' + count + '; COMMIT; BEGIN')
      sample(db, 1, 1)
      res.end('reviewed')
    }
  })
} else {
  db.exec('CREATE TABLE objects(id INTEGER PRIMARY KEY, generation INTEGER, reviewed INTEGER, payload BLOB) STRICT; BEGIN IMMEDIATE')
  for (let i = 0; i < count; i += 1024) {
    db.exec(`WITH RECURSIVE ids(id) AS (VALUES(${i + 1}) UNION ALL SELECT id+1 FROM ids WHERE id<${i + 1024})
      INSERT INTO objects SELECT id,0,0,CAST(printf('%08d',id)||zeroblob(59992) AS BLOB) FROM ids`)
    console.log('stored', i + 1024)
  }
  db.exec('COMMIT')
  assert.ok(fs.statSync(path).size > ram)
  assert.equal(db.prepare('PRAGMA journal_mode=WAL').get().journal_mode, 'wal')
  if (mapped) {
    enableMapping(db)
    sample(db, 0, 0)
    checkMapping(db, 'publisher', 1)
  }
  db.exec('BEGIN IMMEDIATE')
  const reader = spawn('/fat/bin/node', [__filename, 'reader', ...(mapped ? ['mapped'] : [])], { stdio: 'inherit' })
  reader.on('close', code => { throw new Error('reviewer exited early ' + code) })
  serve('warehouse ready', {
    '/publish' (res) {
      res.end('publishing')
      setImmediate(() => {
        for (let i = 0; i < count; i += 1024) {
          db.exec(`UPDATE objects SET generation=1, payload=CAST(printf('%08d',100000+id)||zeroblob(59992) AS BLOB)
            WHERE id>${i} AND id<=${i + 1024}`)
          console.log('published', i + 1024)
        }
        db.exec('COMMIT')
        assert.ok(fs.statSync(path + '-wal').size > ram)
        assert.equal(checkpoint(), 1)
        console.log('snapshot blocked checkpoint')
      })
    },
    '/sync' (res) {
      sample(db, 1, 1)
      const sync = spawn('/fat/bin/sync', [], { stdio: 'inherit' })
      sync.on('close', (code, signal) => {
        assert.equal(signal, null)
        assert.equal(code, 0)
        res.end('synced')
      })
    }
  })
}
