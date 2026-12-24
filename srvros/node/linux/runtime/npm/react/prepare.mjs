import assert from 'node:assert/strict'
import { existsSync, readFileSync, renameSync, writeFileSync } from 'node:fs'

assert(!existsSync('deps'))
assert(!existsSync('node_modules'))
for (const [name, script, src] of [
  ['typed', 'tsc && vite build', 'src/main.ts'],
  ['react-app', 'tsc -b && vite build', 'src/App.tsx']
]) {
  const pkg = JSON.parse(readFileSync(name + '/package.json'))
  assert.equal(pkg.name, name)
  assert.equal(pkg.scripts.dev, 'vite')
  assert.equal(pkg.scripts.preview, 'vite preview')
  assert.equal(pkg.scripts.build, script)
  assert(existsSync(name + '/' + src))
  assert(!existsSync(name + '/node_modules'))
  assert(!existsSync(name + '/package-lock.json'))
}
assert(!existsSync('package.json'))
assert(!existsSync('package-lock.json'))
assert(!existsSync('npm-shrinkwrap.json'))
if (existsSync('config/package.json')) {
  for (const file of ['package.json', 'package-lock.json']) renameSync('config/' + file, file)
} else {
  assert(!existsSync('config/package-lock.json'))
  const root = { name: 'typed-frontends', private: true, workspaces: ['typed', 'react-app'] }
  if (process.argv[2] === '--incremental') {
    root.devDependencies = { 'oxlint-tsgolint': '7.1.2000' }
  }
  writeFileSync('package.json', JSON.stringify(root, null, 2) + '\n')
  console.log('Fresh workspaces without lockfiles or overrides')
}
console.log('TypeScript templates verified')
