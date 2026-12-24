'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const { join } = require('node:path');

function checkBin(link, target) {
  assert(fs.lstatSync(link).isSymbolicLink());
  assert.equal(fs.realpathSync.native(link), target);
  assert(fs.statSync(link).mode & 0o111);
}

const [id] = fs.readdirSync('/vol/cache/_npx');
const cache = join('/vol/cache/_npx', id);
checkBin(cache + '/node_modules/.bin/json5', cache + '/node_modules/json5/lib/cli.js');
assert.equal(require(cache + '/node_modules/json5/package.json').version, '2.2.3');
assert.deepEqual(require(cache + '/package.json')._npx.packages, ['json5@2.2.3']);
assert(!fs.existsSync(cache + '/concurrency.lock'));
assert(!fs.existsSync('/vol/release/node_modules'));
assert(!fs.existsSync('/vol/release/package-lock.json'));

const bin = '/vol/global/bin/semver';
const pkg = '/vol/global/lib/node_modules/semver';
if (process.argv[2] === 'removed') {
  assert.equal(fs.lstatSync(bin, { throwIfNoEntry: false }), undefined);
  assert(!fs.existsSync(pkg));
  // npm retires packages and bins under temporary names before deleting
  // their contents. A successful exit can still leave cleanup warnings.
  for (const dir of ['/vol/global/lib/node_modules', '/vol/global/bin']) {
    if (fs.existsSync(dir)) {
      assert.deepEqual(fs.readdirSync(dir).filter(name => name !== '.package-lock.json'), []);
    }
  }
  console.log('global uninstall preserved npx cache');
} else {
  checkBin(bin, pkg + '/bin/semver.js');
  assert.equal(require(pkg + '/package.json').version, '7.7.4');
  assert.equal(require('./release/input.json').channel, 'west branch');
  // npm refreshes directory locks by inode and whole-second mtime.
  const scratch = '/vol/clock-check';
  fs.mkdirSync(scratch);
  const before = fs.statSync(scratch);
  fs.utimesSync(scratch, 1700000001, 1700000002);
  const after = fs.statSync(scratch);
  assert.equal(after.ino, before.ino);
  assert.equal(after.mtimeMs, 1700000002000);
  const held = fs.openSync(scratch, 'r');
  try {
    fs.rmdirSync(scratch);
    fs.mkdirSync(scratch);
    const removed = fs.fstatSync(held);
    assert(removed.isDirectory());
    assert.equal(removed.ino, before.ino);
    assert.equal(removed.nlink, 0);
    assert(fs.statSync(scratch).nlink > 0);
  } finally {
    fs.closeSync(held);
  }
  fs.rmdirSync(scratch);

  const fd = fs.openSync(scratch, 'wx');
  try {
    fs.futimesSync(fd, 1700000001, 1700000003);
    assert.equal(fs.fstatSync(fd).mtimeMs, 1700000003000);
  } finally {
    fs.closeSync(fd);
    fs.unlinkSync(scratch);
  }
  // Keep a directory stream open while an unrelated, earlier VFS entry
  // disappears. npm recursively removes multiple subtrees in parallel.
  const earlier = '/vol/earlier';
  fs.writeFileSync(earlier, '');
  fs.mkdirSync(scratch);
  for (const name of ['one', 'two', 'three']) fs.writeFileSync(join(scratch, name), '');
  const dir = fs.opendirSync(scratch, { bufferSize: 1 });
  try {
    const names = [dir.readSync().name];
    fs.unlinkSync(earlier);
    for (let entry; (entry = dir.readSync());) names.push(entry.name);
    assert.deepEqual(names.sort(), ['one', 'three', 'two']);
  } finally {
    dir.closeSync();
  }
  fs.rmSync(scratch, { recursive: true });
  console.log('global and cached bin links verified');
}
