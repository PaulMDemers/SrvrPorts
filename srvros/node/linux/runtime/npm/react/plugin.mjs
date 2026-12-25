import assert from 'node:assert/strict'
import { mkdirSync, writeFileSync } from 'node:fs'
import { connect } from './rpc.mjs'

const root = '/vol/typed/examples'
mkdirSync(root, { recursive: true })
process.chdir(root)
mkdirSync('node_modules/fence', { recursive: true })
writeFileSync('node_modules/fence/package.json', JSON.stringify({
  name: 'fence', version: '1.0.0',
  typescript: { contentMapper: { exec: ['node', '/vol/config/mapper.mjs'] } }
}))
writeFileSync('tsconfig.json', JSON.stringify({
  compilerOptions: { strict: true, types: [], module: 'esnext', moduleResolution: 'bundler' },
  contentMappers: [{ package: 'fence', extensions: ['.example'], include: ['*.example'] }]
}))
const text = '# Café\n~~~ts\nexport const title: string = "Profile"\n~~~\n'
writeFileSync('card.example', text)
const rootUri = 'file://' + root
const uri = rootUri + '/card.example'
const textDocument = { uri }
const { send, request, close } = connect('../../node_modules/.bin/tsc', ['--lsp', '--stdio'])
try {
  await request('initialize', {
    processId: process.pid, rootUri, workspaceFolders: [{ uri: rootUri, name: 'examples' }],
    capabilities: { textDocument: { diagnostic: {}, hover: {} } },
    initializationOptions: { runExternalCode: true, nodeExecutablePath: process.execPath }
  })
  send({ method: 'initialized', params: {} })
  await request('custom/setContentMapperContributions', {
    openDocuments: [textDocument], contributions: [{ contributorId: 'fence', extensions: ['.example'] }]
  })
  send({ method: 'textDocument/didOpen', params: {
    textDocument: { uri, version: 1, languageId: 'example', text }
  } })
  const hover = await request('textDocument/hover', { textDocument, position: { line: 2, character: 15 } })
  assert.match(JSON.stringify(hover.contents), /title: string/)
  const diagnostics = async () => (await request('textDocument/diagnostic', { textDocument })).items
  assert.deepEqual(await diagnostics(), [])
  send({ method: 'textDocument/didChange', params: {
    textDocument: { uri, version: 2 }, contentChanges: [{ text: text.replace('"Profile"', '123') }]
  } })
  assert((await diagnostics()).some(d => d.code === 2322 && d.range.start.line === 2))
  send({ method: 'textDocument/didClose', params: { textDocument } })
  await request('shutdown')
  send({ method: 'exit' })
} finally {
  await close()
}
console.log('Mapped hover and diagnostics passed')
