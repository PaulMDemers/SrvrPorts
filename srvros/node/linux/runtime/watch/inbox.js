'use strict';

// A producer atomically publishes orders into a new subdirectory. The
// consumer only opens complete orders, then writes a durable stock report.
const fs = require('node:fs');
const { spawn } = require('node:child_process');
const { once } = require('node:events');
const assert = require('node:assert/strict');
const inbox = '/fat/orders';
const batch = inbox + '/west';
const stock = '/fat/stock.csv';

function publish() {
  fs.mkdirSync(batch);
  for (const [id, sku, units] of [[1, 'tea', 8], [2, 'coffee', 5], [3, 'tea', 4]]) {
    fs.writeFileSync(batch + '/incoming.tmp', JSON.stringify({ sku, units }));
    fs.renameSync(batch + '/incoming.tmp', batch + '/' + id + '.json');
  }
  console.log('published 3 orders');
}

async function consume() {
  fs.mkdirSync(inbox);
  const timeout = setTimeout(() => { throw Error('order delivery timeout'); }, 120000);
  const shallow = [];
  const top = fs.watch(inbox, (event, name) => shallow.push([event, name]));
  const feed = fs.promises.watch(inbox, { recursive: true });
  const orders = new Map();
  const receipt = (async () => {
    for await (const { eventType, filename } of feed) {
      if (eventType !== 'rename' || !/^west\/[1-3]\.json$/.test(filename)) continue;
      const order = JSON.parse(await fs.promises.readFile(inbox + '/' + filename, 'utf8'));
      orders.set(filename, order);
      if (orders.size === 3) break;
    }
  })();
  const child = spawn(process.execPath, [__filename, 'publish'], { stdio: 'inherit' });
  const [[status]] = await Promise.all([once(child, 'exit'), receipt]);
  assert.equal(status, 0);
  top.close();
  assert(shallow.some(([type, name]) => type === 'rename' && name === 'west'));
  assert(shallow.every(([, name]) => name === 'west'));
  const totals = new Map();
  for (const { sku, units } of orders.values())
    totals.set(sku, (totals.get(sku) || 0) + units);
  const rows = [...totals].sort().map(row => row.join(','));
  await fs.promises.writeFile(stock, rows.join('\n') + '\n', { flush: true });
  clearTimeout(timeout);
  console.log('indexed 3 orders from another process');
}

if (process.argv[2] === 'publish') publish();
else consume().catch(error => { console.error(error); process.exit(1); });
