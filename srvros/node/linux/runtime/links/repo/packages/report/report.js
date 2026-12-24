#!/usr/bin/env node
'use strict';

const fs = require('node:fs');
const assert = require('node:assert/strict');
const { total } = require('@market/price');
const { execFile } = require('node:child_process');
assert.deepEqual(process.argv.slice(2), ['west branch']);
assert.equal(process.env.npm_lifecycle_event, 'report');
assert.equal(fs.readFileSync('../../version.txt', 'utf8').trim(), '1.2.4');
assert.equal(fs.readFileSync('../../phase.txt', 'utf8'), 'postinstall');
assert.equal(process.cwd(), '/vol/packages/report');
assert.equal(require.resolve('@market/price'), '/vol/packages/price/index.js');
const items = [{ count: 4, cents: 135 }, { count: 3, cents: 209 }];
const report = { lines: items.length, cents: total(items) };
fs.writeFileSync('../../report.json', JSON.stringify(report));
fs.linkSync('../../report.json', '../../snapshot.json');
console.log('workspace sales total', report.cents);
execFile('semver', ['-r', '^7.0.0', '6.8.1', '7.7.4', '8.0.0'], (err, stdout) => {
  if (err) throw err;
  assert.equal(stdout.trim(), '7.7.4');
  console.log('semver child verified');
});
