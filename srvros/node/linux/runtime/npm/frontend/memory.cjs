'use strict';
const assert = require('node:assert/strict');
const { getHeapStatistics } = require('node:v8');
const MiB = 1024 * 1024;
const limit = getHeapStatistics().heap_size_limit / MiB;
const rss = () => Math.floor(process.memoryUsage.rss() / MiB);
console.log('V8 limit MiB', limit, 'free MiB', Math.floor(process.availableMemory() / MiB), 'resident MiB', rss());
if (process.argv[2] === 'override') {
  assert(limit >= 96 && limit <= 144);
  console.log('explicit heap limit verified');
} else {
  assert(limit > 256 && limit <= 520);
  const buffer = Buffer.allocUnsafe(192 * MiB);
  for (let i = 0; i < buffer.length; i += 4096) buffer[i] = (i >>> 12) & 255;
  for (let i = 0; i < buffer.length; i += 4096) assert.equal(buffer[i], (i >>> 12) & 255);
  console.log('resident MiB after touching 192 MiB', rss());
  assert(rss() > 320);
  console.log('expanded mapping storage verified');
}
