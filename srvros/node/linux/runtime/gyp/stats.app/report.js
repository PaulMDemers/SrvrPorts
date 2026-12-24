'use strict'

const assert = require('node:assert/strict')
const fs = require('node:fs')
const summarize = require('./build/Debug/stats.node')
const feed = fs.readFileSync('/fat/apps/frames.app/received.txt')
assert.equal(summarize(Buffer.alloc(0)), '0 records, 0 bytes')
assert.equal(summarize(Buffer.from('a\nb')), '2 records, 3 bytes')
const report = summarize(feed)
assert.equal(report, '20 records, ' + feed.length + ' bytes')
fs.writeFileSync(__dirname + '/report.txt', report)
console.log('feed summary', report)
