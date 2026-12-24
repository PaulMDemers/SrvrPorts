import assert from 'node:assert/strict'
import { once } from 'node:events'
import { readFileSync, writeFileSync } from 'node:fs'
import { basename, dirname, join } from 'node:path'
import { createInterface } from 'node:readline'
import { createServer, version } from 'vite'

const project = process.argv[2]
assert(['typed', 'react-app'].includes(project))
const root = join('/vol', project)
process.chdir(root)
const file = join(root, project === 'typed' ? 'src/main.ts' : 'src/App.tsx')
const original = readFileSync(file, 'utf8')
const changed = original.replace('Get started', 'Edited on SrvrOS')
assert.notEqual(original, changed)
const server = await createServer({
  root, server: { host: '0.0.0.0', port: 5173, strictPort: true, open: false }
})
const input = createInterface({ input: process.stdin, terminal: false })
let edited = false
try {
  if (!server.watcher.getWatched()[dirname(file)]?.includes(basename(file))) {
    await once(server.watcher, 'ready')
  }
  await server.listen()
  console.log('Vite', version, project)
  console.log('dev ready', server.httpServer.address().port)
  for await (const line of input) {
    if (line === 'stop') break
    assert.equal(line, 'edit')
    assert(!edited)
    server.watcher.on('change', path => {
      if (path === file) console.log('source change observed')
    })
    edited = true
    writeFileSync(file, changed)
  }
} finally {
  input.close()
  await server.close()
  if (edited) writeFileSync(file, original)
}
assert(edited)
console.log('dev closed', project)
