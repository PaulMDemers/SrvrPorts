import assert from 'node:assert/strict'
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { setTimeout as delay } from 'node:timers/promises'
import { connect } from './rpc.mjs'
import { version } from 'typescript'

// A checked JavaScript companion to the generated TypeScript project.
const root = '/vol/typed/companion'
const cache = '/vol/editor-cache'
const types = cache + '/typescript/' + version.split('.').slice(0, 2).join('.') + '/node_modules/'
const warm = existsSync(types + '@types/lodash/index.d.ts')
mkdirSync(root, { recursive: true })
process.chdir(root)
writeFileSync('jsconfig.json', JSON.stringify({
  compilerOptions: { checkJs: true, strict: true, types: [], module: 'esnext', moduleResolution: 'bundler' },
  typeAcquisition: { enable: true }
}))
const text = "import { chunk } from 'lodash'\nexport const pages = chunk([1, 2], 'two')\n"
writeFileSync('pages.js', text)
const rootUri = 'file://' + root
const uri = rootUri + '/pages.js'
const textDocument = { uri }
const { send, request, close } = connect('../../node_modules/.bin/tsc', ['--lsp', '--stdio'], {
  ...process.env, PATH: '/fat/bin', HOME: '/vol', XDG_CACHE_HOME: cache,
  npm_config_cache: cache + '/npm', npm_config_progress: 'false', npm_config_audit: 'false', npm_config_fund: 'false'
})
try {
  await request('initialize', {
    processId: process.pid, rootUri, workspaceFolders: [{ uri: rootUri, name: 'companion' }],
    capabilities: { textDocument: { diagnostic: {}, hover: {} } }
  })
  send({ method: 'initialized', params: {} })
  send({ method: 'textDocument/didOpen', params: {
    textDocument: { uri, version: 1, languageId: 'javascript', text }
  } })
  const diagnostics = async () => (await request('textDocument/diagnostic', { textDocument })).items
  const initial = await diagnostics()
  if (!warm) assert(initial.some(d => d.code === 2307))
  console.log('Type acquisition', warm ? 'warm' : 'cold')
  // Files appear before npm completes extraction. Wait for the language
  // service to adopt the declarations before reading their manifests.
  let issues = initial
  const ready = () => issues.some(d => d.code === 2345 && d.range.start.line === 1)
  for (let i = 0; i < 80 && !ready(); i++) {
    await delay(5000)
    issues = await diagnostics()
  }
  assert(ready(), JSON.stringify(issues))
  for (const pkg of ['types-registry', '@types/lodash']) {
    console.log('Acquired', pkg, JSON.parse(readFileSync(types + pkg + '/package.json')).version)
  }
  const hover = await request('textDocument/hover', { textDocument, position: { line: 1, character: 15 } })
  assert(JSON.stringify(hover.contents).includes('pages: number[][]'))
  send({ method: 'textDocument/didChange', params: {
    textDocument: { uri, version: 2 }, contentChanges: [{ text: text.replace("'two'", '2') }]
  } })
  assert.deepEqual(await diagnostics(), [])
  send({ method: 'textDocument/didClose', params: { textDocument } })
  await request('shutdown')
  send({ method: 'exit' })
} finally {
  await close()
}
console.log('Automatic type acquisition passed')
