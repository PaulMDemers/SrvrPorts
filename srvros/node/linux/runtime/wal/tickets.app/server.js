'use strict'

const assert = require('node:assert/strict')
const http = require('node:http')
const { spawn } = require('node:child_process')
const { open, seats, initialize } = require('./store')
const writer = open()
assert.equal(writer.prepare('PRAGMA journal_mode=WAL').get().journal_mode, 'wal')
initialize(writer)
assert.equal(writer.prepare('PRAGMA wal_checkpoint(TRUNCATE)').get().busy, 0)
const reader = open('tickets', true)
const other = open()
reader.exec('BEGIN')
assert.equal(seats(reader), 0)
assert.equal(seats(other), 0)

const legacy = open('standby')
assert.equal(legacy.prepare('PRAGMA journal_mode').get().journal_mode, 'delete')
initialize(legacy)
const busy = e => (e.errcode & 255) === 5
const report = () => JSON.stringify({ snapshot: seats(reader), current: seats(other) })
const server = http.createServer((req, res) => {
  res.setHeader('Connection', 'close')
  res.setHeader('Content-Type', 'application/json')
  if (req.method === 'POST' && req.url === '/contend') {
    for (const db of [writer, legacy]) assert.throws(() => db.exec('BEGIN IMMEDIATE'), busy)
    return res.end('both writers busy')
  }
  if (req.method === 'GET' && req.url === '/sales') return res.end(report())
  if (req.method === 'POST' && req.url === '/seat/1') {
    writer.exec('BEGIN IMMEDIATE')
    assert.throws(() => other.exec('BEGIN IMMEDIATE'), busy)
    const sale = writer.prepare('UPDATE seat SET buyer=? WHERE id=1 AND buyer IS NULL')
    if (!sale.run('customer-1').changes) {
      writer.exec('ROLLBACK')
      return res.writeHead(409).end(report())
    }
    assert.equal(seats(other), 0)
    writer.exec('COMMIT')
    const result = other.prepare('PRAGMA wal_checkpoint(PASSIVE)').get()
    assert.ok(result.log > result.checkpointed)
    assert.equal(seats(reader), 0)
    assert.equal(seats(other), 1)
    return res.writeHead(201).end(report())
  }
  if (req.method === 'POST' && req.url === '/checkpoint') {
    reader.exec('COMMIT')
    assert.equal(seats(reader), 1)
    other.close()
    // Only the other process holds snapshots now.
    assert.equal(writer.prepare('PRAGMA wal_checkpoint(TRUNCATE)').get().busy, 1)
    legacy.exec("BEGIN IMMEDIATE; UPDATE seat SET buyer='blocked' WHERE id=1")
    assert.throws(() => legacy.exec('COMMIT'), busy)
    legacy.exec('ROLLBACK')
    return res.end('remote readers blocked checkpoint and commit')
  }
  if (req.method !== 'POST' || req.url !== '/batch') return res.writeHead(404).end()
  assert.equal(seats(writer), 2)
  assert.equal(seats(legacy), 0)
  // Both pagers spill uncommitted changes. Keep both transactions live
  // across the host's forced stop, including the standing WAL reader.
  for (const db of [writer, legacy]) {
    db.exec(`PRAGMA cache_size=4; PRAGMA cache_spill=ON; BEGIN IMMEDIATE;
             UPDATE seat SET buyer='pending' WHERE buyer IS NULL`)
    assert.equal(seats(db), 16)
  }
  assert.equal(seats(reader), 2)
  // Force the kernel's dirty file buffers to disk without committing
  // either transaction. The test then loses the running VM and its RAM.
  const sync = spawn('/fat/bin/sync', [], { stdio: 'inherit' })
  sync.on('close', (code, signal) => {
    assert.equal(signal, null)
    assert.equal(code, 0)
    assert.equal(writer.isTransaction, true)
    assert.equal(legacy.isTransaction, true)
    res.writeHead(202).end('{"pending":true}')
    console.log('transactions open after sync')
  })
})
server.listen(0, '0.0.0.0', () => console.log('tickets ready', server.address().port))

const desk = spawn('/fat/bin/node', [__dirname + '/desk.js'], { stdio: 'inherit' })
desk.on('close', (code, signal) => {
  throw new Error('second desk exited early ' + code + ' ' + signal)
})
