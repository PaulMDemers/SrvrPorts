'use strict'

const assert = require('node:assert/strict')
const http = require('node:http')
const { open, writer, balances, audit, transaction, receipt } = require('./store')
const db = open()
assert.equal(audit(db), 128)
assert.equal(receipt(db, 'batch-128'), 'Shipment 128 · ' + 'parts received '.repeat(12))
const append = writer(db)
const server = http.createServer(async (req, res) => {
  res.setHeader('Connection', 'close')
  res.setHeader('Content-Type', 'application/json')
  if (req.method === 'GET' && req.url === '/stock') return res.end(JSON.stringify(balances(db)))
  if (req.method !== 'POST' || req.url !== '/transfer') return res.writeHead(404).end()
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
  if (!order || !Number.isSafeInteger(order.units) || order.units < 1) return res.writeHead(400).end()
  try {
    transaction(db, () => {
      append('credit', 'south', order.units, 'Received from north')
      append('debit', 'north', -order.units, 'Sent to south')
    })
  } catch (err) {
    if ((err.errcode & 255) !== 19) throw err // SQLITE_CONSTRAINT
    return res.writeHead(409).end(JSON.stringify(balances(db)))
  }
  assert.equal(audit(db), 130)
  res.writeHead(201).end(JSON.stringify(balances(db)))
  server.close(() => db.close())
})
server.listen(0, '0.0.0.0', () => console.log('ledger ready', server.address().port))
