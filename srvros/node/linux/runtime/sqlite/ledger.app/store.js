'use strict'

const assert = require('node:assert/strict')
const { DatabaseSync } = require('node:sqlite')
const payload = require('./build/Release/payload.node')

function open (readOnly = false) {
  const db = new DatabaseSync(__dirname + '/stock.db', { readOnly })
  db.exec('PRAGMA foreign_keys=ON; PRAGMA synchronous=FULL')
  assert.equal(db.prepare('PRAGMA journal_mode').get().journal_mode, 'delete')
  assert.equal(db.prepare('PRAGMA synchronous').get().synchronous, 2)
  return db
}

function transaction (db, write) {
  db.exec('BEGIN IMMEDIATE')
  try {
    write()
    db.exec('COMMIT')
  } catch (err) {
    db.exec('ROLLBACK')
    throw err
  }
}

function writer (db) {
  const change = db.prepare('UPDATE stock SET units = units + :amount WHERE site = :site')
  const append = db.prepare('INSERT INTO movement VALUES (?, ?, ?, ?, ?)')
  return (id, site, amount, note) => {
    const raw = Buffer.from(note)
    const blob = payload.pack(raw)
    assert.equal(change.run({ site, amount }).changes, 1)
    append.run(id, site, amount, raw.length, blob)
  }
}

function balances (db) {
  return Object.fromEntries(db.prepare('SELECT site, units FROM stock ORDER BY site')
    .all().map(row => [row.site, row.units]))
}

function audit (db) {
  assert.equal(db.prepare('PRAGMA integrity_check').get().integrity_check, 'ok')
  assert.equal(db.prepare('PRAGMA foreign_key_check').all().length, 0)
  const totals = db.prepare(`
    SELECT s.site, sum(m.amount) AS total FROM stock s
    JOIN movement m ON s.site = m.site GROUP BY s.site
  `).all()
  assert.deepEqual(Object.fromEntries(totals.map(row => [row.site, row.total])), balances(db))
  return db.prepare('SELECT count(*) AS records FROM movement').get().records
}

function receipt (db, id) {
  const row = db.prepare('SELECT bytes, note FROM movement WHERE id = ?').get(id)
  return row && payload.unpack(row.note, row.bytes).toString()
}

module.exports = { open, transaction, writer, balances, audit, receipt }
