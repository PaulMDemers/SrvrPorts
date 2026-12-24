'use strict'

const assert = require('node:assert/strict')
const fs = require('node:fs')
const native = require('bufferutil/build/Release/bufferutil.node')
const util = require('bufferutil')
assert.equal(util.mask, native.mask)
assert.equal(util.unmask, native.unmask)

// Prove that ws actually takes both native paths on the large frame.
const calls = []
for (const name of ['mask', 'unmask']) {
  const implementation = native[name]
  util[name] = (...args) => {
    calls.push(name)
    return implementation(...args)
  }
}

const { Sender, Receiver } = require('ws')
const payload = Buffer.from('SrvrOS shipping update 101: east 1075g west 830g\n'.repeat(20))
const frame = Sender.frame(payload, {
  fin: true, mask: true, opcode: 2, readOnly: true, rsv1: false,
})
const receiver = new Receiver({ isServer: true })
process.exitCode = 1
receiver.on('message', (data, binary) => {
  assert.deepEqual(calls, ['mask', 'unmask'])
  assert.equal(binary, true)
  assert.deepEqual(data, payload)
  fs.writeFileSync(__dirname + '/received.txt', data)
  console.log('native WebSocket frame verified')
  process.exitCode = 0
})
receiver.end(Buffer.concat(frame))
