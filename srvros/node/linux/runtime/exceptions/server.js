'use strict'

const assert = require('node:assert/strict')
const http = require('node:http')
const { DatabaseSync } = require('node:sqlite')
const { quote, stats } = require('./quotes.node')
const db = new DatabaseSync(__dirname + '/quotes.db')
const total = () => db.prepare('SELECT sum(amount) AS total FROM quotes').get().total
assert.equal(total(), 3525)
let requests = 0
const server = http.createServer(async (req, res) => {
  let body = ''
  for await (const part of req) body += part
  const { sku, qty, cents } = JSON.parse(body)
  db.exec('BEGIN')
  let status = 201
  let message
  try {
    db.prepare('INSERT INTO quotes VALUES (?, 0)').run(sku)
    db.prepare('UPDATE quotes SET amount=? WHERE sku=?').run(quote(qty, cents), sku)
    db.exec('COMMIT')
    message = 'saved'
  } catch (error) {
    db.exec('ROLLBACK')
    if (!(error instanceof RangeError)) throw error
    status = 422
    message = error.code
  }
  res.writeHead(status, { Connection: 'close' })
  res.end(message + ' ' + total())
  if (++requests === 3) {
    server.close()
    assert.deepEqual(stats(), { sequence: 103, cleanups: 3 })
    db.close()
    console.log('quotes: rolled back both native exceptions and committed the next request')
  }
})
server.listen(0, '0.0.0.0', () => console.log('quotes ready', server.address().port))
