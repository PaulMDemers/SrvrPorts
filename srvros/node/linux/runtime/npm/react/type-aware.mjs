import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { realpathSync, writeFileSync, unlinkSync } from 'node:fs'

process.chdir('/vol/typed')
assert(!process.env.OXLINT_TSGOLINT_PATH)
assert.equal(realpathSync('../node_modules/.bin/tsgolint'),
  '/vol/node_modules/oxlint-tsgolint/srvros/tsgolint')
const file = 'src/jobs.ts'
function lint (shouldFail) {
  const result = spawnSync('../node_modules/.bin/oxlint',
    ['--type-aware', '-D', 'typescript/no-floating-promises', file], { encoding: 'utf8' })
  if (result.error) throw result.error
  const output = result.stdout + result.stderr
  console.log(output)
  assert.equal(result.status, shouldFail ? 1 : 0)
  if (shouldFail) {
    assert.match(output, /no-floating-promises/)
    assert(output.includes(file))
  } else {
    assert.match(output, /Found 0 warnings and 0 errors/)
  }
}

// Keep the call expression identical. Only the inferred return type changes.
const source = 'function load() { return Promise.resolve(42) }\nload()\n'
writeFileSync(file, source, { flag: 'wx' })
try {
  lint(true)
  writeFileSync(file, source.replace('Promise.resolve(42)', '42'))
  lint(false)
} finally {
  unlinkSync(file)
}
console.log('Oxlint distinguished Promise and number return types')
