import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { readFileSync } from 'node:fs'
import { messages } from './rpc.mjs'

// Legacy tsserver plugins need the JavaScript language service. Keep that
// compiler out of the Vite dependency tree and use an editor probe location.
process.chdir('/vol/react-app')
const file = process.cwd() + '/src/App.tsx'
const original = readFileSync(file, 'utf8')
const host = '/vol/editor-host'
const server = spawn(process.execPath, [host + '/node_modules/typescript/lib/tsserver.js',
  '--disableAutomaticTypingAcquisition', '--globalPlugins', '@styled/typescript-styled-plugin',
  '--pluginProbeLocations', host, '--noGetErrOnBackgroundUpdate'],
  { stdio: ['pipe', 'pipe', 'inherit'] })
const closed = once(server, 'close')
const replies = messages(server.stdout)
let seq = 0
function send (command, args) {
  server.stdin.write(JSON.stringify({ seq: ++seq, type: 'request', command, arguments: args }) + '\n')
}
async function request (command, args) {
  send(command, args)
  for (;;) {
    const { value, done } = await replies.next()
    assert(!done)
    if (value.type !== 'response') continue
    assert.equal(value.request_seq, seq)
    assert(value.success, value.message)
    return value.body
  }
}
try {
  const prefix = 'const Card = styled.div' + String.fromCharCode(96) + 'displ'
  const fileContent = original + '\n' + prefix + String.fromCharCode(96) + '\n'
  await request('updateOpen', { openFiles: [{ file, fileContent, projectRootPath: process.cwd() }] })
  const location = { file, line: original.split('\n').length + 1, offset: prefix.length + 1 }
  const items = await request('completionInfo', location)
  assert(items.entries.some(item => item.name === 'display'))
  console.log('Styled plugin CSS completion passed')
} finally {
  send('exit')
  server.stdin.end()
  for await (const _ of replies) {}
  assert.deepEqual(await closed, [0, null])
}
assert.equal(readFileSync(file, 'utf8'), original)
