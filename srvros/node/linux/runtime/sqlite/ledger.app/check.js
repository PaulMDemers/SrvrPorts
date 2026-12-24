'use strict'

const assert = require('node:assert/strict')
const { DatabaseSync } = require('node:sqlite')
const db = new DatabaseSync(':memory:')
try {
  assert.equal(db.prepare('SELECT sqlite_version() AS version').get().version, process.versions.sqlite)
  db.function('twice', n => n * 2)
  assert.equal(db.prepare('SELECT twice(?) AS result').get(21).result, 42)
  const query = db.prepare('SELECT ? AS value')
  query.setReadBigInts(true)
  assert.equal(query.get(9007199254740993n).value, 9007199254740993n)
  assert.throws(() => db.loadExtension('disabled'))
  console.log('native sqlite', process.versions.sqlite)
} finally {
  db.close()
}
