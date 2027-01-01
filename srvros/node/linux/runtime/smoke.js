'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const { basename } = require('node:path');

assert.equal(process.platform, 'srvros');
assert(Array.isArray(Object.keys(process.env)));
process.env.SRVROS_SMOKE = 'visible';
assert(Object.keys(process.env).includes('SRVROS_SMOKE'));
delete process.env.SRVROS_SMOKE;
assert(!Object.keys(process.env).includes('SRVROS_SMOKE'));
assert.equal(basename(process.execPath), 'node');
console.log('runtime', process.platform, process.versions.v8, process.versions.uv);

// Default to failure if the loop drains before the last callback arrives.
process.exitCode = 1;
const inspector = require('node:inspector');
assert.equal(process.features.inspector, true);
assert.equal(inspector.url(), undefined);
const session = new inspector.Session();
session.connect();
let inspected = false;
session.post('Runtime.getIsolateId', (error, result) => {
  assert.ifError(error);
  assert(result.id.length > 0);
  inspected = true;
  session.disconnect();
});
const order = [];
process.nextTick(() => order.push('tick'));
Promise.resolve().then(() => order.push('promise'));
queueMicrotask(() => order.push('microtask'));
setImmediate(() => {
  order.push('immediate');
  setTimeout(() => {
    order.push('timer');
    fs.stat(__filename, (error, stat) => {
      assert.ifError(error);
      assert(inspected);
      assert(stat.isFile() && stat.size > 0);
      order.push('stat');
      assert.deepEqual(order, ['tick', 'promise', 'microtask', 'immediate', 'timer', 'stat']);
      console.log(order.join(' '));
      process.exitCode = 0;
    });
  }, 10);
});

process.on('beforeExit', code => console.log('beforeExit ' + code));
process.on('exit', code => console.log('exit ' + code));
