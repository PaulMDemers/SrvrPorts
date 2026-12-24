import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { readFileSync } from 'node:fs'
import { version } from 'typescript'

// Exercise the installed CLI and both directions of its stdio transport.
process.chdir('/vol/typed')
const server = spawn('../node_modules/.bin/tsc', ['--lsp', '--stdio'],
  { stdio: ['pipe', 'pipe', 'inherit'] })
const closed = once(server, 'close')
async function * messages () {
  let buffer = Buffer.alloc(0)
  for await (const chunk of server.stdout) {
    buffer = Buffer.concat([buffer, chunk])
    while (true) {
      const boundary = buffer.indexOf('\r\n\r\n')
      if (boundary < 0) break
      const length = /Content-Length: *(\d+)/i.exec(buffer.toString('ascii', 0, boundary))
      assert(length)
      const end = boundary + 4 + Number(length[1])
      if (buffer.length < end) break
      yield JSON.parse(buffer.toString('utf8', boundary + 4, end))
      buffer = buffer.subarray(end)
    }
  }
  assert.equal(buffer.length, 0)
}

const replies = messages()
let sequence = 0
function send (message) {
  const body = JSON.stringify({ jsonrpc: '2.0', ...message })
  server.stdin.write('Content-Length: ' + Buffer.byteLength(body) + '\r\n\r\n' + body)
}

async function request (method, params) {
  const id = ++sequence
  send({ id, method, params })
  for (;;) {
    const { value, done } = await replies.next()
    assert(!done, 'language server exited during ' + method)
    if (value.method) {
      if (value.id !== undefined) {
        // No optional dynamic client capabilities were advertised.
        send({ id: value.id, error: { code: -32601, message: 'Unsupported ' + value.method } })
      }
      continue
    }
    assert.equal(value.id, id)
    assert(!value.error, JSON.stringify(value.error))
    console.log('LSP', method)
    return value.result
  }
}

const rootUri = 'file:///vol/typed'
const uri = rootUri + '/src/main.ts'
const original = readFileSync('src/main.ts', 'utf8')
const textDocument = { uri }
const at = character => ({ textDocument, position: { line: 1, character } })
function edit (version, old, text) {
  const start = { line: 0, character: 22 }
  const end = { ...start, character: start.character + old.length }
  send({ method: 'textDocument/didChange', params: {
    textDocument: { uri, version }, contentChanges: [{ range: { start, end }, text }]
  } })
}
try {
  const { serverInfo, capabilities } = await request('initialize', {
    processId: process.pid, rootUri, workspaceFolders: [{ uri: rootUri, name: 'typed' }],
    capabilities: { textDocument: { diagnostic: {}, hover: {}, completion: {}, definition: {} } }
  })
  assert.equal(serverInfo.version, version)
  assert(capabilities.diagnosticProvider && capabilities.completionProvider)
  send({ method: 'initialized', params: {} })
  const text = 'const label: string = "café"\nexport const upper = label.toUpperCase()\n'
  send({ method: 'textDocument/didOpen', params: {
    textDocument: { uri, version: 1, languageId: 'typescript', text }
  } })
  const hover = await request('textDocument/hover', at(23))
  assert.match(JSON.stringify(hover.contents), /label: string/)
  const definitions = await request('textDocument/definition', at(23))
  assert(definitions.some(location => location.uri === uri && location.range.start.line === 0))
  const completion = await request('textDocument/completion', at(27))
  assert((completion.items ?? completion).some(item => item.label === 'toUpperCase'))
  const diagnostics = async () => (await request('textDocument/diagnostic', { textDocument })).items
  assert.deepEqual(await diagnostics(), [])
  edit(2, '"café"', '42')
  assert((await diagnostics()).some(d => d.code === 2322 && d.range.start.line === 0))
  edit(3, '42', '"fixed"')
  assert.deepEqual(await diagnostics(), [])
  send({ method: 'textDocument/didClose', params: { textDocument } })
  await request('shutdown')
  send({ method: 'exit' })
} finally {
  server.stdin.end()
  // Drain the paused iterator after the last response. Node emits close
  // only after both the child and its output stream have finished.
  for await (const message of replies) assert(message.method)
  await closed
}
assert.deepEqual(await closed, [0, null])
assert.equal(readFileSync('src/main.ts', 'utf8'), original)
console.log('TypeScript LSP hover, definition, completion and incremental diagnostics passed')
