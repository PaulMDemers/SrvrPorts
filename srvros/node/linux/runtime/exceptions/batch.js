'use strict'

const assert = require('node:assert/strict')
const { once } = require('node:events')
const { Worker, isMainThread, parentPort, workerData } = require('node:worker_threads')
const { quote, stats } = require('./quotes.node')

async function run () {
  assert.deepEqual(stats(), { sequence: 100, cleanups: 0 })
  if (!isMainThread) {
    const [sku, count, price] = workerData
    assert.throws(() => quote(0, price), { name: 'RangeError', code: 'ERR_QUANTITY' })
    assert.throws(() => quote(2147483647, price), { name: 'RangeError', code: 'ERR_OVERFLOW' })
    const amount = quote(count, price)
    assert.deepEqual(stats(), { sequence: 103, cleanups: 3 })
    parentPort.postMessage({ sku, amount })
    await once(parentPort, 'message')
    assert.deepEqual(stats(), { sequence: 103, cleanups: 3 })
    return
  }

  const jobs = [['beans', 3, 875], ['tea', 2, 450]]
  const workers = jobs.map(job => new Worker(__filename, { workerData: job }))
  const results = await Promise.all(workers.map(w => once(w, 'message')))
  assert.deepEqual(stats(), { sequence: 100, cleanups: 0 })
  const exits = workers.map(w => once(w, 'exit'))
  for (const w of workers) w.postMessage('done')
  for (const [code] of await Promise.all(exits)) assert.equal(code, 0)

  const { DatabaseSync } = require('node:sqlite')
  const db = new DatabaseSync(__dirname + '/quotes.db')
  db.exec('CREATE TABLE quotes (sku TEXT PRIMARY KEY, amount INTEGER NOT NULL) STRICT')
  const insert = db.prepare('INSERT INTO quotes VALUES (?, ?)')
  db.exec('BEGIN')
  for (const [{ sku, amount }] of results) insert.run(sku, amount)
  db.exec('COMMIT')
  assert.equal(db.prepare('SELECT sum(amount) AS total FROM quotes').get().total, 3525)
  db.close()
  // Worker teardown must leave the main thread's module and TLS alive.
  assert.equal(quote(3, 875), 2625)
  assert.deepEqual(stats(), { sequence: 101, cleanups: 1 })
  console.log('batch: isolated two native workers and committed 3525 cents')
}
run().catch(error => {
  console.error(error)
  process.exit(1)
})
