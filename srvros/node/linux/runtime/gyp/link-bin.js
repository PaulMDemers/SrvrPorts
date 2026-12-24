'use strict'

// Local Node CLI shims for exFAT. Keep the original JS in its package so
// that require() and __dirname resolve from the right directory.
const fs = require('node:fs/promises')
const { dirname } = require('node:path')

module.exports = async ({ to, from, absFrom }) => {
  const source = await fs.readFile(absFrom)
  if (!/^#![^\n]*\bnode\s*\r?\n/.test(source.subarray(0, 256).toString())) {
    throw Error('Unsupported npm bin interpreter: ' + absFrom)
  }
  const launcher = await fs.readFile('/fat/bin/node-gyp')
  const target = Buffer.from(from)
  const length = Buffer.alloc(4)
  length.writeUInt32LE(target.length)
  const file = Buffer.concat([launcher, target, length])
  await fs.mkdir(dirname(to), { recursive: true })
  try {
    await fs.writeFile(to, file, { flag: 'wx', mode: 0o755 })
  } catch (err) {
    if (err.code !== 'EEXIST' || !file.equals(await fs.readFile(to))) throw err
  }
  return true
}
