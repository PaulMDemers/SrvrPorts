'use strict'

// Two HTTP services share an archive of fixed-size binary records. A report
// pins the old version while the publisher replaces every record in one WAL.
const assert = require('node:assert/strict')
const { DatabaseSync } = require('node:sqlite')
const { spawn } = require('node:child_process')
const http = require('node:http')
const path = __dirname + '/archive.db'
const role = process.argv[2]
const count = 4608
const db = new DatabaseSync(path, { timeout: 0 })
db.exec('PRAGMA synchronous=FULL; PRAGMA wal_autocheckpoint=0')
const checkpoint = () => db.prepare('PRAGMA wal_checkpoint(TRUNCATE)').get().busy
function verify (connection, version, reviewed) {
  const row = connection.prepare(`SELECT count(*) AS n,
    sum(length(payload)) AS bytes, sum(version) AS total,
    sum(reviewed) AS reviews FROM records`).get()
  assert.deepEqual([row.n, row.bytes, row.total, row.reviews],
    [count, count * 3840, count * version, reviewed])
  const last = connection.prepare('SELECT payload, reviewed FROM records WHERE id=?').get(count)
  assert.equal(last.reviewed, reviewed)
  assert.equal(Buffer.from(last.payload).subarray(0, 8).toString(), String(count + version * 10000).padStart(8, '0'))
}

function serve (label, handlers) {
  const server = http.createServer((req, res) => {
    res.setHeader('Connection', 'close')
    const handler = handlers[req.url]
    if (req.method !== 'POST' || !Object.hasOwn(handlers, req.url)) return res.writeHead(404).end()
    handler(res)
  })
  server.listen(0, '0.0.0.0', () => console.log(label, server.address().port))
}

if (role === 'recover') {
  verify(db, 1, 1)
  assert.equal(db.prepare('PRAGMA integrity_check').get().integrity_check, 'ok')
  assert.equal(checkpoint(), 0)
  db.close()
  const audit = new DatabaseSync(path, { readOnly: true })
  verify(audit, 1, 1)
  audit.close()
  console.log('recovered, checkpointed and reopened 4608 records')
} else if (role === 'report') {
  db.exec('BEGIN')
  verify(db, 0, 0)
  serve('report ready', {
    '/contend' (res) {
      assert.throws(() => db.exec('UPDATE records SET reviewed=1 WHERE id=1'),
        e => (e.errcode & 255) === 5)
      res.end('writer busy')
    },
    '/review' (res) {
      verify(db, 0, 0)
      db.exec('COMMIT')
      verify(db, 1, 0)
      db.exec(`BEGIN IMMEDIATE; UPDATE records SET reviewed=1 WHERE id=${count}; COMMIT`)
      db.exec('BEGIN')
      verify(db, 1, 1)
      res.end('snapshot advanced and reviewed')
    }
  })
} else {
  db.exec(`PRAGMA page_size=4096;
    CREATE TABLE records(id INTEGER PRIMARY KEY, version INTEGER, reviewed INTEGER, payload BLOB) STRICT;
    WITH RECURSIVE ids(id) AS (VALUES(1) UNION ALL SELECT id+1 FROM ids WHERE id<${count})
    INSERT INTO records SELECT id,0,0,CAST(printf('%08d',id)||zeroblob(3832) AS BLOB) FROM ids`)
  assert.equal(db.prepare('PRAGMA journal_mode=WAL').get().journal_mode, 'wal')
  db.exec('BEGIN IMMEDIATE')
  const report = spawn('/fat/bin/node', [__filename, 'report'], { stdio: 'inherit' })
  report.on('close', code => { throw new Error('report exited early ' + code) })
  serve('publisher ready', {
    '/publish' (res) {
      db.exec(`UPDATE records SET version=1,
        payload=CAST(printf('%08d',id+10000)||zeroblob(3832) AS BLOB); COMMIT`)
      assert.equal(checkpoint(), 1)
      res.end('published, reader blocked checkpoint')
    },
    '/sync' (res) {
      verify(db, 1, 1)
      const sync = spawn('/fat/bin/sync', [], { stdio: 'inherit' })
      sync.on('close', (code, signal) => {
        assert.equal(signal, null)
        assert.equal(code, 0)
        res.end('synced both commits')
      })
    }
  })
}
