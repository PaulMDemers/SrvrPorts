'use strict'

const assert = require('node:assert/strict')
const Database = require('better-sqlite3')
const filename = __dirname + '/orders.db'

function open (options) {
  const db = new Database(filename, options)
  db.pragma('foreign_keys = ON')
  db.pragma('synchronous = FULL')
  assert.equal(db.pragma('journal_mode', { simple: true }), 'delete')
  assert.equal(db.pragma('synchronous', { simple: true }), 2)
  return db
}

function writer (db) {
  const debit = db.prepare('UPDATE product SET available = available - @qty WHERE sku = @sku')
  const insert = db.prepare('INSERT INTO orders VALUES (@id, @sku, @qty, @receipt)')
  return db.transaction(({ id, sku, qty }) => {
    const receipt = Buffer.from('Café · ' + id + '\0' + sku + ' × ' + qty)
    if (debit.run({ sku, qty }).changes !== 1) throw Error('unknown product')
    insert.run({ id, sku, qty, receipt })
  })
}

function summary (db) {
  const { count, cents } = db.prepare(`
    SELECT count(*) AS count, sum(qty * price) AS cents
    FROM orders JOIN product USING(sku)
  `).get()
  const available = db.prepare('SELECT available FROM product ORDER BY sku').pluck().all()
  return { count, cents, available }
}

module.exports = { open, writer, summary, filename }
