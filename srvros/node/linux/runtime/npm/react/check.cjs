'use strict'
const assert = require('node:assert/strict')
const fs = require('node:fs')
const { createRequire } = require('node:module')
const { execFileSync } = require('node:child_process')
const root = createRequire('/vol/package.json')
const { checkPlatform } = require('/fat/apps/npm.app/node_modules/npm-install-checks')
const embedded = fs.existsSync('/vol/node_modules/rollup/srvros/package.json')
const provider = name => embedded ? '/vol/node_modules/' + name.split('/')[0].slice(1) + '/srvros' : name
const target = { os: ['srvros'], cpu: ['x64'], libc: ['srvros'] }
assert.equal(process.platform, 'srvros')
checkPlatform(target)
for (const mismatch of [{ os: 'linux' }, { cpu: 'arm64' }, { libc: 'glibc' }, { os: ['!srvros'] }]) {
  assert.throws(() => checkPlatform({ ...target, ...mismatch }), { code: 'EBADPLATFORM' })
}
for (const [name, version] of [['@rollup/rollup-srvros-x64', '4.40.2'], ['@esbuild/srvros-x64', '0.25.12']]) {
  const pkg = root(provider(name) + '/package.json')
  assert.equal(pkg.name, name)
  assert.equal(pkg.version, version)
  checkPlatform(pkg)
  const path = root.resolve(provider(name))
  assert.equal(fs.readFileSync(path).toString('hex', 0, 4), '7f454c46')
}
for (const name of ['@rollup/wasm-node', '@rollup/rollup-linux-x64-gnu', '@esbuild/linux-x64', 'fsevents']) {
  assert(!fs.existsSync('/vol/node_modules/' + name))
}
assert(!process.env.ESBUILD_BINARY_PATH)
assert.equal(execFileSync('/vol/node_modules/.bin/esbuild', ['--version'], { encoding: 'utf8' }).trim(), '0.25.12')
console.log('npm platform selection and esbuild verified')

async function test() {
  const binding = root(provider('@rollup/rollup-srvros-x64'))
  const native = root('/vol/node_modules/rollup/dist/native.js')
  assert.equal(binding.parse, native.parse)
  assert.equal(binding.parseAsync, native.parseAsync)
  const { parseAst, parseAstAsync } = root('rollup/parseAst')
  const source = 'export const label = "東京 🌎"'
  const program = parseAst(source)
  assert.equal(program.body[0].declaration.declarations[0].init.value, '東京 🌎')
  assert.equal((await parseAstAsync(source)).end, source.length)
  assert.equal(parseAst('<div />', { jsx: true }).body[0].expression.type, 'JSXElement')
  assert.throws(() => parseAst('const = !'), { code: 'PARSE_ERROR' })
  const bytes = Buffer.from('SrvrOS')
  assert.equal(native.xxhashBase16(bytes), '16903fe555d08f1a0974ecf0700cd56f')
  assert.equal(native.xxhashBase36(bytes), 'bmdhx1j3wrk8p22puehttnba5')
  assert.equal(native.xxhashBase64Url(bytes), 'WkD_lVdCPGgl07PBwDNVv')
  const results = await Promise.all(Array.from({ length: 8 }, (_, i) => parseAstAsync('export default ' + i)))
  results.forEach((program, i) => assert.equal(program.body[0].declaration.value, i))
  console.log('native Rollup parsing verified')
}
test()
