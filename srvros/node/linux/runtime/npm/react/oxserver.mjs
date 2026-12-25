import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { connect } from './rpc.mjs'

process.chdir('/vol/react-app')
const rootUri = 'file:///vol/react-app'
const uri = rootUri + '/src/App.tsx'
const original = readFileSync('src/App.tsx', 'utf8')
const { send, request, close } = connect('../node_modules/.bin/oxlint', ['--lsp'])
try {
  const { serverInfo, capabilities } = await request('initialize', {
    processId: process.pid, rootUri, workspaceFolders: [{ uri: rootUri, name: 'react-app' }],
    capabilities: { textDocument: { diagnostic: {} }, workspace: { diagnostics: { refreshSupport: true } } }
  })
  assert.equal(serverInfo.name, 'oxlint')
  assert(capabilities.diagnosticProvider && capabilities.codeActionProvider)
  const text = original + '\nif (true) useState(1)\ndebugger;\n'
  send({ method: 'initialized', params: {} })
  send({ method: 'textDocument/didOpen', params: {
    textDocument: { uri, version: 1, languageId: 'typescriptreact', text }
  } })
  const diagnostics = async () => (await request('textDocument/diagnostic', { textDocument: { uri } })).items
  const issues = await diagnostics()
  const hook = d => d.code === 'react-hooks(rules-of-hooks)'
  assert(issues.some(hook))
  const pause = issues.find(d => d.code === 'eslint(no-debugger)')
  assert(pause)
  const actions = await request('textDocument/codeAction', {
    textDocument: { uri }, range: pause.range, context: { diagnostics: [pause], only: ['quickfix'] }
  })
  const [edit] = actions.find(action => action.kind === 'quickfix').edit.changes[uri]
  const { start, end } = edit.range
  assert.equal(start.line, end.line)
  const lines = text.split('\n')
  const line = lines[start.line]
  lines[start.line] = line.slice(0, start.character) + edit.newText + line.slice(end.character)
  send({ method: 'textDocument/didChange', params: {
    textDocument: { uri, version: 2 }, contentChanges: [{ text: lines.join('\n') }]
  } })
  const after = await diagnostics()
  assert(after.some(hook) && !after.some(d => d.code === pause.code))
  send({ method: 'textDocument/didChange', params: {
    textDocument: { uri, version: 3 }, contentChanges: [{ text: original }]
  } })
  assert.deepEqual(await diagnostics(), [])
  send({ method: 'textDocument/didClose', params: { textDocument: { uri } } })
  await request('shutdown', null)
  send({ method: 'exit', params: null })
} finally {
  await close()
}
assert.equal(readFileSync('src/App.tsx', 'utf8'), original)
console.log('Oxlint React diagnostics and quick fix passed')
