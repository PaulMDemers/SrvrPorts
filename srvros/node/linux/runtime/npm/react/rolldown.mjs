import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
import { readFileSync } from 'node:fs'

const require = createRequire(import.meta.url)
assert.equal(process.platform, 'srvros')
assert(!process.env.NAPI_RS_NATIVE_LIBRARY_PATH)
assert(!process.env.NAPI_RS_FORCE_WASI)

function checkBinary (name, expected) {
  const base = '/vol/node_modules/' + name
  const client = require(base + '/package.json')
  const provider = require(base + '/srvros/package.json')
  assert.equal(provider.name, expected)
  assert.equal(provider.version, client.version)
  const file = require.resolve(base + '/srvros')
  assert.equal(readFileSync(file).toString('hex', 0, 4), '7f454c46')
  assert(require.cache[file], 'the public client must load ' + file)
  console.log('Loaded', name, client.version, file)
}

console.log('Loading Rolldown')
const { rolldown, VERSION } = await import('rolldown')
checkBinary('rolldown', '@rolldown/binding-srvros-x64')
assert.equal(VERSION, require('/vol/node_modules/rolldown/package.json').version)
const { parseAstAsync } = await import('rolldown/parseAst')
const { transformSync } = await import('rolldown/experimental')
const ts = 'export const value: number = 42'
const result = transformSync('example.ts', ts)
assert.match(result.code, /value = 42/)
const ast = await parseAstAsync(result.code)
assert.equal(ast.body[0].type, 'ExportNamedDeclaration')
console.log('Rolldown native transform and async parse passed')

const bundle = await rolldown({
  input: 'entry.ts',
  plugins: [{
    name: 'virtual-entry',
    resolveId (id) { if (id === 'entry.ts') return '\0entry.ts' },
    async load (id) { if (id === '\0entry.ts') return ts }
  }]
})
try {
  const { output } = await bundle.generate({ format: 'es' })
  assert.match(output[0].code, /42/)
  assert(!output[0].code.includes(': number'))
} finally {
  await bundle.close()
}
console.log('Rolldown plugin and bundle passed')

const css = require('lightningcss')
checkBinary('lightningcss', 'lightningcss-srvros-x64')
const { code } = css.transform({
  filename: 'app.css',
  code: Buffer.from('a { color: #ff0000; }'),
  minify: true
})
assert.equal(code.toString(), 'a{color:red}')
console.log('Lightning CSS native minification passed')
