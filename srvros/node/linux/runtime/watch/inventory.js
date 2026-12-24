'use strict';

// Track stock in 512 stores. Suppliers publish deliveries by renaming a
// complete temporary file. Reconcile the live total with a fresh tree walk.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { once } = require('node:events');
const { watch } = require('chokidar');
const { readdirp } = require('readdirp');
const { moves } = require('./inotify.node');

const root = path.join(__dirname, 'stores');
const shop = path.join(root, 'area31', 'shop15');
const delivery = path.join(shop, 'shipment.txt');
const stock = new Map();
const quantity = file => Number(fs.readFileSync(file, 'utf8'));
const timeout = setTimeout(() => { throw Error('inventory timeout'); }, 240000);

async function main() {
  const feed = watch(root, { usePolling: false, atomic: false, followSymlinks: false });
  feed.on('error', err => { throw err; });
  feed.on('add', file => {
    if (file.endsWith('.txt')) stock.set(file, quantity(file));
  });
  await once(feed, 'ready');
  const directories = Object.keys(feed.getWatched()).length;
  console.log('chokidar ready', directories, 'directories', stock.size, 'files');
  assert(directories >= 545);
  assert.equal(stock.size, 512);

  const fd = moves(shop);
  const published = new Promise(resolve => {
    feed.on('add', file => { if (file === delivery) resolve(); });
  });
  const tmp = path.join(shop, 'delivery.tmp');
  fs.writeFileSync(tmp, '8\n');
  fs.renameSync(tmp, delivery);
  await published;
  const buf = Buffer.alloc(1024);
  const size = fs.readSync(fd, buf, 0, buf.length, null);
  fs.closeSync(fd);
  const pair = [];
  for (let i = 0; i < size;) {
    const length = buf.readUInt32LE(i + 12);
    assert(length && i + 16 + length <= size);
    pair.push([buf.readUInt32LE(i + 4), buf.readUInt32LE(i + 8),
               buf.toString('utf8', i + 16, buf.indexOf(0, i + 16))]);
    i += 16 + length;
  }
  assert(pair[0][1] > 0);
  assert.deepEqual(pair, [[64, pair[0][1], 'delivery.tmp'], [128, pair[0][1], 'shipment.txt']]);
  console.log('native addon confirmed delivery rename');
  await feed.close();
  const sum = [...stock.values()].reduce((a, b) => a + b, 0);
  let audited = 0;
  for await (const entry of readdirp(root, { type: 'files' }))
    audited += quantity(entry.fullPath);
  assert.equal(audited, sum);
  assert.equal(sum, 520);
  clearTimeout(timeout);
  console.log('inventory verified 512 stores', sum, 'units');
}

main().catch(err => { console.error(err); process.exit(1); });
