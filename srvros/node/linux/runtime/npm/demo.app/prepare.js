'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const isOdd = require('is-odd');

assert.equal(process.cwd(), __dirname);
assert.equal(process.env.npm_lifecycle_event, 'postinstall');
assert.equal(process.env.npm_package_name, 'lane-report');
assert.equal(fs.readFileSync('phase.txt', 'utf8').trim(), 'preinstall');
const lanes = { east: [], west: [] };
for (const [id, grams] of JSON.parse(fs.readFileSync('shipments.json', 'utf8'))) {
  lanes[isOdd(id) ? 'east' : 'west'].push(grams);
}
fs.writeFileSync('lanes.json', JSON.stringify(lanes));
console.log('prepared shipping lanes');
