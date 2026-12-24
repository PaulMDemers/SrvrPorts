'use strict'
const assert = require('node:assert/strict')
const { existsSync } = require('node:fs')
const esbuild = require('esbuild')
const installNative = require('/fat/apps/npm.app/native.cjs')
const providers = require('/fat/apps/npm.app/providers.json')

async function test () {
  const version = '0.21.5'
  assert.equal(esbuild.version, version)
  assert.equal(require('esbuild/srvros/package.json').version, version)
  assert(!process.env.ESBUILD_BINARY_PATH)
  const { code } = await esbuild.transform('export const count: number = 42', { loader: 'ts' })
  assert.match(code, /count = 42/)
  esbuild.stop()

  // Unrelated versions and origins pass through without installing a provider.
  // A known public archive with an unexpected digest must fail before writing.
  const info = providers.find(p => p.client === 'esbuild' && p.version === version)
  const node = { name: 'esbuild', version, path: '/vol' }
  await installNative({ ...node, version: '0.0.0' }, info)
  await installNative(node, { ...info, resolved: 'file:other.tgz' })
  await assert.rejects(installNative(node, { ...info, integrity: 'wrong' }), /Unexpected registry integrity/)
  assert(!existsSync('/vol/srvros'))
  console.log('Standalone esbuild and provider checks passed')
}
test()
