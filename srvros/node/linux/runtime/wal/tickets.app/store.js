'use strict'

const assert = require('node:assert/strict')
const { DatabaseSync } = require('node:sqlite')

function open (name = 'tickets', readOnly = false) {
  const db = new DatabaseSync(__dirname + '/' + name + '.db', { readOnly, timeout: 0 })
  db.exec('PRAGMA synchronous=FULL; PRAGMA foreign_keys=ON; PRAGMA wal_autocheckpoint=0')
  assert.equal(db.prepare('PRAGMA synchronous').get().synchronous, 2)
  return db
}

function seats (db) {
  return db.prepare('SELECT count(*) AS sold FROM seat WHERE buyer IS NOT NULL').get().sold
}

function initialize (db) {
  // A page per seat forces real spills in a small pager cache.
  db.exec(`
    CREATE TABLE seat(
      id INTEGER PRIMARY KEY, buyer TEXT, ticket BLOB NOT NULL
    ) STRICT;
    BEGIN IMMEDIATE
  `)
  const add = db.prepare('INSERT INTO seat VALUES (?, NULL, ?)')
  for (let i = 1; i <= 16; ++i) add.run(i, Buffer.alloc(3072, i))
  db.exec('COMMIT')
}

function check (db, sold) {
  assert.equal(db.prepare('PRAGMA integrity_check').get().integrity_check, 'ok')
  assert.equal(seats(db), sold)
  const rows = db.prepare('SELECT * FROM seat ORDER BY id').all()
  assert.equal(rows.length, 16)
  for (const { id, buyer, ticket } of rows) {
    assert.equal(buyer, id <= sold ? 'customer-' + id : null)
    assert.deepEqual(Buffer.from(ticket), Buffer.alloc(3072, id))
  }
}

module.exports = { open, seats, initialize, check }
