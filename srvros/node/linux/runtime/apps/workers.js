'use strict'
const { Worker, isMainThread, parentPort, workerData } = require('node:worker_threads')
const fs = require('node:fs/promises')
const assert = require('node:assert/strict')
const { once } = require('node:events')
const { promisify } = require('node:util')
const gzip = promisify(require('node:zlib').gzip)
const gunzip = promisify(require('node:zlib').gunzip)

async function run () {
  const source = await fs.readFile(__filename)
  if (!isMainThread) {
    const bytes = await gunzip(await gzip(source))
    assert.deepEqual(bytes, source)
    parentPort.postMessage(workerData)
    await once(parentPort, 'message')
    return
  }
  console.log('async filesystem ready')
  // Hold each worker at the message barrier until all four are live.
  const workers = []
  for (let i = 0; i < 4; i++) {
    const w = new Worker(__filename, { workerData: i })
    workers.push(w)
    const [id] = await once(w, 'message')
    assert.equal(id, i)
    console.log('worker ready', i)
  }
  const exits = workers.map(w => once(w, 'exit'))
  for (const w of workers) w.postMessage('stop')
  for (const [code] of await Promise.all(exits)) assert.equal(code, 0)
  console.log('workers passed')
}
run().catch(e => {
  console.error(e)
  process.exit(1)
})
