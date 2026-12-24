'use strict'
const assert = require('node:assert/strict')
const { DatabaseSync } = require('node:sqlite')
const price = require('./invoice.node')
const { total } = require('./totals.node')
assert.throws(() => process.dlopen({ exports: {} }, __dirname + '/broken.so'),
  { code: 'ERR_DLOPEN_FAILED', message: /deliberately_missing/ })
assert.throws(() => price('two', 1, 50), TypeError)
const db = new DatabaseSync(__dirname + '/sales.db')
db.exec('CREATE TABLE sales (sku TEXT PRIMARY KEY, cents INTEGER NOT NULL) STRICT')
const insert = db.prepare('INSERT INTO sales VALUES (?, ?)')
db.exec('BEGIN')
for (const [sku, qty, dollars, cents] of [['beans', 3, 8, 75], ['tea', 2, 4, 50]]) {
  insert.run(sku, price(qty, dollars, cents))
}
db.exec('COMMIT')
const rows = db.prepare('SELECT cents FROM sales ORDER BY sku').all()
assert.equal(total(Uint32Array.from(rows, row => row.cents)), 3525)
db.close()
console.log('invoice: two native addons committed 3525 cents')
