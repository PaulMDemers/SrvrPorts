'use strict'

const assert = require('node:assert/strict')
const fs = require('node:fs')
const { parse } = require('csv-parse/sync')
const { summarize } = require('transit')
const addon = require('transit/build/Release/transit.node')
assert.equal(summarize, addon.summarize)
assert.throws(() => summarize('bad input'), TypeError)
assert.throws(() => summarize(new Uint32Array()), RangeError)
const rows = parse(fs.readFileSync(__dirname + '/times.csv'), { columns: true })
const routes = new Map()
for (const { route, minutes } of rows) {
  if (!routes.has(route)) routes.set(route, [])
  routes.get(route).push(Number(minutes))
}
const report = {}
for (const [route, samples] of routes) {
  const values = Uint32Array.from(samples)
  report[route] = summarize(values)
  assert.deepEqual([...values], samples)
}
fs.writeFileSync(__dirname + '/report.json', JSON.stringify(report))
console.log('imported transit samples', rows.length)
