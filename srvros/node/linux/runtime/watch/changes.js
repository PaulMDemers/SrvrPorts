'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const { once } = require('node:events');
const root = '/fat/project';
const src = root + '/src';
const file = src + '/index';
const timeout = setTimeout(() => { throw Error('watch timeout'); }, 30000);

async function main() {
  fs.mkdirSync(src, { recursive: true });
  fs.writeFileSync(file, 'abcd');
  assert.throws(() => fs.watch(src + '/missing'), { code: 'ENOENT' });
  const tree = fs.watch(root, { recursive: true, encoding: 'buffer' });
  const seen = [];
  tree.on('change', (type, name) => {
    assert(Buffer.isBuffer(name));
    seen.push([type, name.toString()]);
  });
  const direct = fs.watch(file);
  direct.unref().ref();
  const changed = once(direct, 'change');
  const fd = fs.openSync(file, 'r+');
  fs.writeSync(fd, Buffer.from('efgh'), 0, 4, 0);
  fs.closeSync(fd);
  assert.deepEqual(await changed, ['change', 'index']);
  assert.equal(fs.readFileSync(file, 'utf8'), 'efgh');
  direct.close();
  console.log('same-size overwrite passed');

  const ac = new AbortController();
  const iter = fs.promises.watch(src, { signal: ac.signal });
  const first = iter.next();
  let count = 0;
  const single = fs.watch(src, () => { count++; single.close(); });
  // All four names are published before libuv can run a single callback.
  fs.writeFileSync(src + '/ephemeral', '');
  fs.unlinkSync(src + '/ephemeral');
  fs.renameSync(file, src + '/main');
  const item = await first;
  assert.equal(item.value.filename, 'ephemeral');
  assert.equal(item.value.eventType, 'rename');
  ac.abort();
  await assert.rejects(iter.next(), { name: 'AbortError' });
  await new Promise(resolve => setImmediate(resolve));
  tree.close();
  assert.equal(count, 1);
  assert(seen.some(([type, name]) => type === 'change' && name === 'src/index'));
  assert.deepEqual(seen.filter(([type]) => type === 'rename').map(([, name]) => name),
                   ['src/ephemeral', 'src/ephemeral', 'src/index', 'src/main']);
  console.log('recursive Buffer names, transient file, rename pair, close and abort passed');

  const old = fs.watch(src + '/main');
  const oldEvents = [];
  old.on('change', (type, name) => oldEvents.push([type, name]));
  const moved = once(old, 'change');
  fs.writeFileSync(file, 'new');
  fs.renameSync(file, src + '/main');
  await moved;
  const replacement = fs.watch(src + '/main');
  const update = once(replacement, 'change');
  fs.appendFileSync(src + '/main', ' content');
  await update;
  old.close();
  replacement.close();
  assert.deepEqual(oldEvents, [['rename', 'main']]);
  console.log('replacement did not retarget old watcher');

  // Force a stream overflow without returning control to the event loop.
  const burst = fs.watch(src);
  const failed = once(burst, 'error');
  const out = fs.openSync(src + '/main', 'a');
  for (let i = 0; i < 1100; i++) fs.writeSync(out, 'x');
  fs.closeSync(out);
  const [error] = await failed;
  assert.equal(error.code, 'ENOSPC');
  console.log('watch overflow surfaced as ENOSPC');

  const controller = new AbortController();
  const abortable = fs.watch(src, { signal: controller.signal });
  const closed = once(abortable, 'close');
  controller.abort();
  await closed;
  fs.watch(root, { persistent: false }, () => assert.fail('unexpected event'));
  clearTimeout(timeout);
  console.log('watch compatibility passed');
}

main().catch(error => { console.error(error); process.exit(1); });
