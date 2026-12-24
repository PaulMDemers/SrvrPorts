'use strict'

const assert = require('node:assert/strict')
const http = require('node:http')
const { DatabaseSync } = require('node:sqlite')
const { open, writer, summary, filename } = require('./store')
const db = open({ fileMustExist: true })
const place = writer(db)
assert.equal(db.pragma('journal_mode = WAL', { simple: true }), 'wal')
// Pin a report through the other binding while the service takes orders.
const reportDb = new DatabaseSync(filename, { readOnly: true })
const count = reportDb.prepare('SELECT count(*) AS n FROM orders')
reportDb.exec('BEGIN')
const openingCount = count.get().n
const server = http.createServer(async (req, res) => {
  res.setHeader('Connection', 'close')
  res.setHeader('Content-Type', 'application/json')
  const report = status => res.writeHead(status).end(JSON.stringify(summary(db)))
  if (req.method === 'GET' && req.url === '/orders') return report(200)
  if (req.method !== 'POST' || req.url !== '/orders') return res.writeHead(404).end()
  let body = ''
  for await (const chunk of req) {
    if (body.length + chunk.length > 1024) return res.writeHead(413).end()
    body += chunk
  }
  let order
  try {
    order = JSON.parse(body)
  } catch {
    return res.writeHead(400).end()
  }
  if (!order || !['beans', 'tea'].includes(order.sku) || typeof order.id !== 'string' ||
      !/^[a-z0-9-]{1,40}$/.test(order.id) || !Number.isSafeInteger(order.qty) || order.qty < 1) {
    return res.writeHead(400).end()
  }
  try {
    place.immediate(order)
  } catch (error) {
    if (['SQLITE_CONSTRAINT_PRIMARYKEY', 'SQLITE_CONSTRAINT_CHECK'].includes(error.code)) return report(409)
    throw error
  }
  assert.equal(count.get().n, openingCount)
  reportDb.exec('COMMIT')
  assert.equal(count.get().n, openingCount + 1)
  reportDb.close()
  assert.equal(db.pragma('wal_checkpoint(TRUNCATE)')[0].busy, 0)
  // Keep the original orders fixture in DELETE mode between boots.
  assert.equal(db.pragma('journal_mode = DELETE', { simple: true }), 'delete')
  console.log('mixed WAL snapshot verified')
  report(201)
  server.close(() => db.close())
})
server.listen(0, '0.0.0.0', () => console.log('orders ready', server.address().port))
