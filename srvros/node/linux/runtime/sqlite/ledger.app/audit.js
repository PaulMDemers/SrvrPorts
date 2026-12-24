'use strict'

const assert = require('node:assert/strict')
const { open, balances, audit, receipt } = require('./store')
const db = open(true)
try {
  assert.equal(audit(db), 130)
  assert.deepEqual(balances(db), { north: 175, south: 145 })
  assert.equal(receipt(db, 'credit'), 'Received from north')
  assert.equal(receipt(db, 'debit'), 'Sent to south')
  assert.throws(() => db.exec('DELETE FROM movement'), { code: 'ERR_SQLITE_ERROR' })
  console.log('read-only ledger verified 130 records')
} finally {
  db.close()
}
