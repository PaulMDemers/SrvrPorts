'use strict'

// A second ticket desk. The host sends each request only after the other
// server has completed its transaction step, without timing assumptions.
const assert = require('node:assert/strict')
const http = require('node:http')
const { open, seats, check } = require('./store')
const sales = open()
const standby = open('standby')
sales.exec('BEGIN IMMEDIATE')
standby.exec('BEGIN IMMEDIATE')
const desk = http.createServer((req, res) => {
  res.setHeader('Connection', 'close')
  if (req.method !== 'POST') return res.writeHead(405).end()
  if (req.url === '/observe') {
    for (const db of [sales, standby]) {
      db.exec('ROLLBACK; BEGIN')
      assert.equal(seats(db), 0)
    }
    return res.end('snapshots pinned')
  }
  if (req.url === '/seat/2') {
    // The first desk has sold seat 1, but the pinned snapshot predates it.
    assert.equal(seats(sales), 0)
    assert.equal(seats(standby), 0)
    standby.exec('COMMIT')
    sales.exec('COMMIT')
    check(sales, 1)
    sales.exec("BEGIN IMMEDIATE; UPDATE seat SET buyer='customer-2' WHERE id=2; COMMIT")
    check(sales, 2)
    sales.exec('BEGIN')
    assert.equal(seats(sales), 2)
    return res.writeHead(201).end('second sale committed')
  }
  if (req.url === '/audit') {
    assert.equal(seats(sales), 2)
    return res.end('two visible sales')
  }
  res.writeHead(404).end()
})
desk.listen(0, '0.0.0.0', () => console.log('second desk ready', desk.address().port))
