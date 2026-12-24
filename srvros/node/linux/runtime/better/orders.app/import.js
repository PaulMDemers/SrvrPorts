'use strict'

const assert = require('node:assert/strict')
const { open, writer, summary } = require('./store')
const db = open()
db.exec(`
  CREATE TABLE product (
    sku TEXT PRIMARY KEY, price INTEGER NOT NULL, available INTEGER NOT NULL CHECK (available >= 0)
  ) STRICT;
  CREATE TABLE orders (
    id TEXT PRIMARY KEY, sku TEXT NOT NULL REFERENCES product, qty INTEGER NOT NULL CHECK (qty > 0),
    receipt BLOB NOT NULL
  ) STRICT;
  CREATE INDEX orders_by_product ON orders(sku);
  INSERT INTO product VALUES ('beans', 875, 500), ('tea', 450, 500);
`)
const place = writer(db)
db.transaction(() => {
  for (let i = 1; i <= 200; ++i) {
    place({ id: 'batch-' + i, sku: i % 2 ? 'beans' : 'tea', qty: i % 2 ? 2 : 1 })
  }
  // The failed insert rolls back its own debit to a savepoint.
  assert.throws(() => place({ id: 'batch-1', sku: 'tea', qty: 5 }),
    { code: 'SQLITE_CONSTRAINT_PRIMARYKEY' })
  assert.equal(db.inTransaction, true)
}).immediate()
assert.deepEqual(summary(db), { count: 200, cents: 220000, available: [300, 400] })
db.close()
console.log('committed 200 orders with savepoint rollback')
