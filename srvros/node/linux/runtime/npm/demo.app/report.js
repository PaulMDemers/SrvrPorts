'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const isOdd = require('is-odd');
const { total } = require('lane-totals');

assert.throws(() => total([1]), TypeError);
assert.equal(total(new Uint32Array([0xffffffff, 2])), 4294967297);
assert.throws(() => process.dlopen({ exports: {} }, __filename), { code: 'ERR_DLOPEN_FAILED' });
console.log('addon checks passed');
const marker = require.resolve('lane-totals/installed.txt');
assert.equal(fs.readFileSync(marker, 'utf8').trim(), 'install');
const lanes = require('./lanes.json');

assert.equal(isOdd(101), true);
assert.equal(isOdd(102), false);
const report = {};
for (const [name, weights] of Object.entries(lanes))
  report[name] = total(Uint32Array.from(weights));
fs.writeFileSync(__dirname + '/report.json', JSON.stringify(report));
console.log('shipment grams', report.east, report.west);
