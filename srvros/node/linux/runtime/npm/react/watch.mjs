import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import fs from 'node:fs'
import module from 'node:module'
import path from 'node:path'
import { createInterface } from 'node:readline'
import url from 'node:url'
import getExePath from '../node_modules/typescript/lib/getExePath.js'

// Launch the resolved executable so SIGTERM reaches the watcher directly.
const tsc = getExePath({ fs, module, path, url })
process.chdir('/vol/typed')
const sink = fs.openSync('/dev/null', 'r+')
try {
  assert(fs.fstatSync(sink).isCharacterDevice())
  assert.equal(fs.writeSync(sink, 'discard'), 7)
  assert.equal(fs.readSync(sink, Buffer.alloc(8)), 0)
} finally {
  fs.closeSync(sink)
}
const file = 'src/main.ts'
const original = fs.readFileSync(file, 'utf8')
const child = spawn(tsc, ['--watch', '--pretty', 'false', '--preserveWatchOutput', '--noEmit'],
  { stdio: ['ignore', 'pipe', 'inherit'] })
const closed = once(child, 'close')
const lines = createInterface({ input: child.stdout })[Symbol.asyncIterator]()

async function cycle (errors, filename) {
  let output = ''
  for (;;) {
    const { value, done } = await lines.next()
    assert(!done, 'compiler stopped watching')
    console.log(value)
    output += value + '\n'
    if (/Watching for file changes/.test(value)) break
  }
  assert(output.includes('Found ' + errors + ' error'))
  if (filename) assert.match(output, /Starting incremental compilation/)
  if (errors) {
    assert(output.includes(filename))
    assert.match(output, /TS2322/)
  }
}

const extra = 'src/added.ts'
const saved = file + '.saving'
assert(!fs.existsSync(extra) && !fs.existsSync(saved))
try {
  await cycle(0)
  const bad = '\nexport const answer: number = "bad"\n'
  fs.writeFileSync(file, original + bad)
  await cycle(1, file)
  fs.writeFileSync(saved, original)
  fs.renameSync(saved, file)
  await cycle(0, file)
  fs.writeFileSync(extra, bad, { flag: 'wx' })
  await cycle(1, extra)
  fs.unlinkSync(extra)
  await cycle(0, extra)
} finally {
  child.kill('SIGTERM')
  const [status, signal] = await closed
  if (fs.readFileSync(file, 'utf8') !== original) fs.writeFileSync(file, original)
  for (const name of [saved, extra]) if (fs.existsSync(name)) fs.unlinkSync(name)
  assert.equal(signal, 'SIGTERM')
  assert.equal(status, null)
}
console.log('TypeScript incremental edit, rename, create and delete passed')
