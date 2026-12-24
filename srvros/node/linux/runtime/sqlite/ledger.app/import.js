'use strict'

const assert = require('node:assert/strict')
const { open, transaction, writer, balances, audit, receipt } = require('./store')
const { pack, unpack } = require('./build/Release/payload.node')
const raw = Buffer.from('packing slip '.repeat(512))
const compressed = pack(raw)
assert.ok(compressed.length < raw.length)
assert.deepEqual(unpack(compressed, raw.length), raw)
assert.throws(() => unpack(compressed, raw.length - 1), /Invalid compressed record/)
assert.throws(() => unpack(compressed, -1), RangeError)

const db = open()
try {
  db.exec(`
    CREATE TABLE stock(site TEXT PRIMARY KEY, units INTEGER NOT NULL CHECK(units >= 0)) STRICT;
    CREATE TABLE movement(id TEXT PRIMARY KEY, site TEXT NOT NULL REFERENCES stock(site),
                          amount INTEGER NOT NULL, bytes INTEGER NOT NULL, note BLOB NOT NULL) STRICT;
    CREATE INDEX site_history ON movement(site, id);
    INSERT INTO stock VALUES ('north', 0), ('south', 0);
  `)
  const append = writer(db)
  transaction(db, () => {
    for (let i = 1; i <= 128; i++) {
      const north = i % 2 === 1
      append('batch-' + i, north ? 'north' : 'south', north ? 3 : 2,
        'Shipment ' + i + ' · ' + 'parts received '.repeat(12))
    }
  })
  assert.throws(() => transaction(db, () => {
    append('discard', 'north', 10, 'should roll back')
    append('invalid', 'south', -200, 'insufficient stock')
  }), { code: 'ERR_SQLITE_ERROR' })
  assert.equal(receipt(db, 'discard'), undefined)
  assert.equal(audit(db), 128)
  assert.deepEqual(balances(db), { north: 192, south: 128 })
  console.log('stock import committed 128 and rolled back invalid batch')
} finally {
  db.close()
}
