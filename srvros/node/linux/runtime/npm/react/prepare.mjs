import assert from 'node:assert/strict'
import { existsSync, readFileSync, renameSync } from 'node:fs'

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
}
for (const file of ['package.json', 'package-lock.json']) {
  assert(!existsSync(file))
  renameSync('config/' + file, file)
}
console.log('TypeScript templates verified')
