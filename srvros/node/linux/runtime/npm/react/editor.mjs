import assert from 'node:assert/strict'
import { connect } from './rpc.mjs'
import { readFileSync } from 'node:fs'
import { version } from 'typescript'

// Exercise the installed CLI and both directions of its stdio transport.
process.chdir('/vol/typed')
const { send, request, close } = connect('../node_modules/.bin/tsc', ['--lsp', '--stdio'])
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
  await close()
}
assert.equal(readFileSync('src/main.ts', 'utf8'), original)
console.log('TypeScript LSP hover, definition, completion and incremental diagnostics passed')
