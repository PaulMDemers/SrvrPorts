'use strict'

const assert = require('node:assert/strict')
const clock = require('microtime')
const extractor = require('msgpackr-extract')

// Require the same native objects via explicit paths. This also catches a
// package selecting one of its bundled prebuilds instead of our build.
assert.equal(clock, require('./node_modules/microtime/build/Release/microtime.node'))
assert.equal(extractor, require('./node_modules/msgpackr-extract/build/Release/extract.node'))

// msgpackr captures the function at module initialization. Count actual
// extractions, since its optional native loader silently falls back to JS.
const extract = extractor.extractStrings
let calls = 0
extractor.extractStrings = (...args) => {
  const result = extract(...args)
  calls++
  return result
}
const codec = require('msgpackr')
assert.equal(codec.isNativeAccelerationEnabled, true)

function readArchive (bytes) {
  const before = calls
  const records = codec.unpack(bytes)
  assert.ok(calls > before, 'archive must use the native extractor')
  return records
}

module.exports = { clock, codec, readArchive }
