'use strict'
const assert = require('node:assert/strict')
const { DatabaseSync } = require('node:sqlite')
const price = require('./invoice.node')
const db = new DatabaseSync(__dirname + '/sales.db', { readOnly: true })
const rows = db.prepare('SELECT sku, cents FROM sales ORDER BY sku').all()
assert.deepEqual(rows.map(row => [row.sku, row.cents]),
  [['beans', price(3, 8, 75)], ['tea', price(2, 4, 50)]])
assert.equal(db.prepare('PRAGMA integrity_check').get().integrity_check, 'ok')
db.close()
console.log('invoice: reopened and verified native prices')
