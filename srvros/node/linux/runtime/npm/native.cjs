'use strict'

// Used by the SDK-equipped npm image only, after pacote has authenticated
// and unpacked the client and before Arborist runs its lifecycle scripts.
const { readdir, readFile, writeFile, mkdir, chmod } = require('node:fs/promises')
const { dirname, join } = require('node:path')
const { checkPlatform } = require('npm-install-checks')
const providers = require('./providers.json')
const semver = require('semver')

async function replace (root, file, needle, text) {
  const path = join(root, file)
  const source = await readFile(path, 'utf8')
  if (source.split(needle).length !== 2) {
    throw new Error('Unexpected platform selector in ' + path)
  }
  await writeFile(path, source.replace(needle, () => text))
}

module.exports = async function installNative (node, extracted) {
  // npm aliases change the directory name, not the registry package identity.
  const client = node.packageName || node.package?.name || node.name
  const provider = providers.find(p => p.client === client && p.version === node.version)
  if (!provider || extracted.resolved !== provider.resolved) return
  if (extracted.integrity !== provider.integrity) {
    throw new Error('Unexpected registry integrity for ' + node.name + '@' + node.version)
  }
  const source = join(__dirname, provider.directory)
  const pkg = JSON.parse(await readFile(join(source, 'package.json')))
  checkPlatform(pkg)
  if (pkg.version !== node.version || pkg.name !== provider.name) {
    throw new Error('Mismatched SrvrOS provider for ' + node.name)
  }

  // A private directory lives and dies with its client, survives npm prune,
  // and permits independent versions at different depths in the same tree.
  const dest = join(node.path, 'srvros')
  await mkdir(dest)
  if (dirname(pkg.main) !== '.') await mkdir(join(dest, dirname(pkg.main)))
  for (const file of ['package.json', pkg.main, ...provider.notices]) {
    await writeFile(join(dest, file), await readFile(join(source, file)), { flag: 'wx' })
  }
  await chmod(join(dest, pkg.main), 0o755)
  if (client === 'esbuild') {
    const key = 'var knownUnixlikePackages = {'
    for (const file of ['bin/esbuild', 'lib/main.js', 'install.js']) {
      const dir = file === 'install.js' ? './srvros' : '../srvros'
      await replace(node.path, file, key, key + '\n  "srvros x64 LE": "' + dir + '",')
    }
  } else if (client === 'typescript') {
    // Keep the client's path ownership and realpath checks for this local package.
    const key = 'function resolvePlatformPackageJson(fromPackageJsonPath, name) {'
    await replace(node.path, 'lib/getExePath.js', key, key +
      '\n        if (name === "@typescript/typescript-srvros-x64") return path.join(path.dirname(fromPackageJsonPath), "srvros", "package.json");')
  } else if (client === 'oxlint-tsgolint') {
    await replace(node.path, 'bin/tsgolint.js',
      "`@oxlint-tsgolint/${process.platform}-${process.arch}/tsgolint${process.platform === 'win32' ? '.exe' : ''}`",
      "'../srvros'")
  } else if (client === 'oxlint') {
    const key = 'else if (process.platform === "android") {'
    await replace(node.path, 'dist/bindings.js', key,
      'else if (process.platform === "srvros" && process.arch === "x64") return require("../srvros");\n\t' + key)
  } else if (client === 'rolldown') {
    const files = await readdir(join(node.path, 'dist/shared'))
    const bindings = files.filter(file => /^binding-[\w-]+\.mjs$/.test(file))
    if (bindings.length !== 1) throw new Error('Unexpected Rolldown binding layout')
    const key = 'else if (process.platform === "android") {'
    await replace(node.path, 'dist/shared/' + bindings[0], key,
      'else if (process.platform === "srvros" && process.arch === "x64") return __require("../../srvros");\n\t\t' + key)
  } else if (client === 'lightningcss') {
    await replace(node.path, 'node/index.js', 'let native;\ntry {',
      'let native;\nif (process.platform === "srvros" && process.arch === "x64") native = require("../srvros");\nelse try {')
  } else if (client === 'rollup') {
    const key = 'const bindingsByPlatformAndArch = {'
    await replace(node.path, 'dist/native.js', key,
      key + "\n\tsrvros: { x64: { base: 'srvros-x64' } },")
    await replace(node.path, 'dist/native.js', 'const localName = ',
      "const localName = platform === 'srvros' ? '../srvros' : ")
  }
}

// Avoid another Node runtime between Oxlint's protocol pipes and Go.
// Only change bin-links' input for this exact public tarball. Keep the
// adapted JS entry available to callers that launch it explicitly.
module.exports.binPackage = function binPackage (node) {
  const pkg = node.package
  if (pkg.name !== 'oxlint-tsgolint' || !providers.some(p =>
    p.client === pkg.name && p.version === pkg.version &&
    p.resolved === node.resolved && p.integrity === node.integrity)) return pkg
  return { ...pkg, bin: { tsgolint: 'srvros/tsgolint' } }
}

// Supply a preference at npm's range-selection step only. The normal
// policy, engine, publication time, deprecation and avoid checks still run.
module.exports.preferred = function preferred (packument, range) {
  const candidates = providers.filter(p => {
    if (packument.name !== p.client) return false
    const dist = packument.versions?.[p.version]?.dist
    return dist?.tarball === p.resolved && dist.integrity === p.integrity
  })
  return semver.maxSatisfying(candidates.map(p => p.version), range)
}
