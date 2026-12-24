'use strict'

const assert = require('node:assert/strict')
const { open, filename, summary } = require('./store')
const db = open({ readonly: true, fileMustExist: true })
assert.equal(db.readonly, true)
assert.throws(() => db.exec('DELETE FROM orders'), { code: 'SQLITE_READONLY' })
assert.deepEqual(summary(db), { count: 201, cents: 222625, available: [297, 400] })
const rows = db.prepare('SELECT id, sku, qty, receipt FROM orders ORDER BY id')
assert.equal(rows.columns()[3].table, 'orders')
let count = 0
for (const { id, sku, qty, receipt } of rows.iterate()) {
  assert.deepEqual(receipt, Buffer.from('Café · ' + id + '\0' + sku + ' × ' + qty))
  count++
}
assert.equal(count, 201)
db.close()

// Reopen through the other binding in the same process after releasing the lock.
const { DatabaseSync } = require('node:sqlite')
const native = new DatabaseSync(filename, { readOnly: true })
assert.equal(native.prepare("SELECT qty FROM orders WHERE id = 'web-1'").get().qty, 3)
assert.equal(native.prepare('PRAGMA integrity_check').get().integrity_check, 'ok')
native.close()
console.log('read-only audit verified 201 orders through both bindings')
