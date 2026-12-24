'use strict';

const fs = require('node:fs');
const assert = require('node:assert/strict');
const { once } = require('node:events');
const p = fs.promises;

async function run() {
  process.chdir('/vol');
  await p.symlink('packages/price', 'relative');
  await p.symlink('/vol/relative', 'absolute');
  assert.equal(await p.readlink('relative'), 'packages/price');
  assert.equal(await p.realpath('absolute'), '/vol/packages/price');
  await p.writeFile('absolute/list', 'old');
  assert.equal(await p.readFile('packages/price/list', 'utf8'), 'old');
  await p.symlink('absent', 'dangling');
  assert((await p.lstat('dangling')).isSymbolicLink());
  await assert.rejects(p.stat('dangling'), { code: 'ENOENT' });
  await assert.rejects(p.writeFile('dangling', '', { flag: 'wx' }), { code: 'EEXIST' });
  await p.writeFile('dangling', 'created');
  assert.equal(await p.readFile('absent', 'utf8'), 'created');
  await p.symlink('cycle', 'cycle');
  await assert.rejects(p.stat('cycle'), { code: 'ELOOP' });
  await p.unlink('cycle');
  await p.link('absent', 'alias');
  await assert.rejects(p.link('absent', 'alias'), { code: 'EEXIST' });
  await assert.rejects(p.link('alias', '/fat/copy'), { code: 'EXDEV' });
  await p.rename('absent', 'alias');
  assert.equal((await p.stat('absent')).nlink, 2);
  const reader = await p.open('alias', 'r');
  const watch = fs.watch('dangling');
  const timeout = setTimeout(() => { throw Error('missing alias event'); }, 10000);
  try {
    const changed = once(watch, 'change');
    await p.appendFile('alias', '!');
    assert.equal((await changed)[0], 'change');
    assert.equal(await reader.readFile('utf8'), 'created!');
    await p.unlink('absent');
    assert.equal((await reader.stat()).nlink, 1);
  } finally {
    clearTimeout(timeout);
    watch.close();
    await reader.close();
  }
  await p.unlink('dangling');
  await p.rename('relative', 'moved');
  assert.equal(await p.readlink('moved'), 'packages/price');
  console.log('Node file aliases verified');
}

run().catch(error => { console.error(error); process.exitCode = 1; });
