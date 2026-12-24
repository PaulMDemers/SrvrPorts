'use strict'

const assert = require('node:assert/strict')
const fs = require('node:fs')
const { clock, codec, readArchive } = require('./native')
const readings = require('./readings.json')

const start = Date.now()
const [sec, usec] = clock.nowStruct()
assert.ok(Number.isInteger(sec) && Number.isInteger(usec) && usec >= 0 && usec < 1000000)
const seconds = clock.nowDouble()
const events = readings.map(([station, celsius]) => ({
  station, celsius, timestamp: clock.now()
}))
const end = Date.now()
for (const stamp of [sec * 1000000 + usec, Math.round(seconds * 1000000),
  ...events.map(e => e.timestamp)]) {
  assert.ok(Number.isSafeInteger(stamp) && stamp > 0)
  assert.ok(stamp >= start * 1000 && stamp < (end + 1) * 1000)
}
const file = __dirname + '/events.msgpack'
fs.writeFileSync(file, codec.pack(events))
assert.deepEqual(readArchive(fs.readFileSync(file)), events)
console.log('recorded station events', events.length)
