'use strict'
const assert = require('node:assert/strict')
const pick = require('/fat/apps/npm.app/node_modules/npm-pick-manifest')
const providers = require('/fat/apps/npm.app/providers.json')

function selection () {
  const p = providers.find(p => p.client === 'rollup')
  const good = { name: 'rollup', version: p.version, dist: { tarball: p.resolved, integrity: p.integrity } }
  const newer = { name: 'rollup', version: '4.99.0' }
  const metadata = {
    name: 'rollup',
    versions: { [p.version]: good, [newer.version]: newer },
    'dist-tags': { latest: newer.version }
  }
  const choose = (spec, opts = {}) => pick(metadata, spec, { srvrosNative: true, ...opts }).version
  assert.equal(choose('^4.36.0'), p.version)
  assert.equal(choose('^4.36.0', { srvrosNative: false }), newer.version)
  assert.equal(choose('latest'), newer.version)
  assert.equal(choose(newer.version), newer.version)
  assert.equal(choose('^4.90.0'), newer.version)
  assert.equal(choose('^4.36.0', { avoid: p.version }), newer.version)
  good.dist.integrity = 'unexpected'
  assert.equal(choose('^4.36.0'), newer.version)
  console.log('Native range and explicit selection passed')
}

async function check () {
  selection()
  assert(!process.env.ESBUILD_BINARY_PATH)
  for (const [alias, version] of [['classic', '0.21.5'], ['modern', '0.28.1']]) {
    const client = require(alias)
    assert.equal(client.version, version)
    assert.equal(require(alias + '/srvros/package.json').version, version)
    const result = await client.transform('const count: number = 42', { loader: 'ts' })
    assert.match(result.code, /count = 42/)
    client.stop()
  }
  const { parseAstAsync } = require('bundler/parseAst')
  const ast = await parseAstAsync('export default 42')
  assert.equal(ast.body[0].declaration.value, 42)
  console.log('Aliased Rollup and both esbuild services passed')
}
check()
