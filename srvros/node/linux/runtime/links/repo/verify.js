'use strict';

const fs = require('node:fs');
const assert = require('node:assert/strict');
const { packages } = require('./package-lock.json');
for (const name of ['price', 'report']) {
  const entry = 'node_modules/@market/' + name;
  assert.equal(packages[entry].link, true);
  assert.equal(packages[entry].resolved, 'packages/' + name);
  assert(fs.lstatSync('/vol/' + entry).isSymbolicLink());
  assert.equal(fs.realpathSync.native('/vol/' + entry), '/vol/packages/' + name);
}
const bin = '/vol/node_modules/.bin/market-report';
assert(fs.lstatSync(bin).isSymbolicLink());
assert.equal(fs.realpathSync.native(bin), '/vol/packages/report/report.js');
assert.equal(require('@market/price').total([{ count: 3, cents: 8 }]), 24);
assert.deepEqual(require('./snapshot.json'), { lines: 2, cents: 1167 });
assert.equal(require('semver/package.json').version, '7.7.4');
assert.equal(fs.realpathSync.native('/vol/node_modules/.bin/semver'), '/vol/node_modules/semver/bin/semver.js');
assert.equal(fs.readFileSync('/vol/completed.txt', 'utf8').trim(), 'postreport');
assert.equal(fs.existsSync('/vol/unexpected.txt'), false);
const current = fs.statSync('/vol/report.json');
assert.equal(current.nlink, 2);
assert.equal(current.ino, fs.statSync('/vol/snapshot.json').ino);
console.log('workspace links and snapshot verified');
