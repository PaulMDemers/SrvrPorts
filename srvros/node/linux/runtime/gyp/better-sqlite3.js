'use strict'

// Port overlay for the published Node-API implementation. Generate only the
// changed files under build/ so clean/rebuild always starts with npm's sources.
const fs = require('node:fs/promises')
const { createHash } = require('node:crypto')

module.exports = async function betterSqlite (source, parse) {
  const dir = 'build/srvros'
  const digest = data => createHash('sha256').update(data).digest('hex')
  if (digest(source) !== 'a265a08fb92d0bbb93f596a53134e58ea89c74faec771725dec6940cea63be3f') {
    throw Error('Expected better-sqlite3 13.2.0 binding.gyp')
  }
  const pkg = JSON.parse(await fs.readFile('package.json', 'utf8'))
  if (pkg.name !== 'better-sqlite3' || pkg.version !== '13.2.0') {
    throw Error('Unsupported better-sqlite3 package')
  }
  async function adapt (file, hash, rewrite) {
    const text = await fs.readFile('src/' + file, 'utf8')
    if (digest(text) !== hash) throw Error('Unexpected better-sqlite3 source: ' + file)
    await fs.writeFile(dir + '/' + file, rewrite(text))
  }
  await fs.mkdir(dir + '/util', { recursive: true })
  await fs.mkdir(dir + '/objects', { recursive: true })
  // SQLite configuration belongs to the shared Node runtime. Use the
  // platform VFS exclusively, including for connections opened read-only.
  await adapt('better_sqlite3.cpp', '1ad1f6729e0884e1a8496b4f0d47a9a576de6e5f9939e0850cf6dcb1e2251d0f',
    text => text.replace('#include <random>', '').replace('Addon::ConfigureURI();', ''))
  await adapt('util/fd-vfs.cpp', 'e8d06b92e81700de96474bebf689fe12b58b79c39a7e1f7deeae19ede0c7dbf8',
    text => text.replace('#ifndef _WIN32', '#if !defined(_WIN32) && !defined(__SRVROS__)')
      .replace('on Windows', 'on SrvrOS'))
  // Preserve per-load type tags without relying on libc++ random_device.
  await adapt('util/helpers.cpp', '71a730d8d2493bd334699335360bf0667a41bff67acd0ffe1191440bae074c8c',
    text => text.replace(/std::random_device rd;[^]*?return \{ random64\(\), random64\(\) \};/,
      `napi_type_tag tag = {};
    sqlite3_randomness(sizeof(tag), &tag);
    if (!(tag.lower | tag.upper)) abort();
    return tag;`))
  await adapt('objects/database.cpp', 'f0e55655f78bc564c0369a1db534b40758211b670f1c319df2555ea589095b75',
    text => text.replace('assert(sqlite3_db_mutex(db_handle) == NULL);', '')
      .replace(/int status = sqlite3_db_config\(db_handle, SQLITE_DBCONFIG_ENABLE_LOAD_EXTENSION[^]*?\n\tstatus =/, 'int status =')
      .replace(/NODE_METHOD\(Database::JS_loadExtension\) \{[^]*?\n\}/,
        'NODE_METHOD(Database::JS_loadExtension) { return ThrowError(info.Env(), "SQLite extensions are unavailable on SrvrOS"); }'))

  // Use the upstream build branch, flags and include expression. Omit its
  // test extension, host prebuild probe, platform settings and LTO.
  const { targets: [target] } = parse(source)
  const [condition, branch] = target.conditions[0]
  const { defines, include_dirs, cflags_cc, sources } = branch
  return JSON.stringify({
    variables: { force_build: 1, prebuild_exists: 0 },
    targets: [{
      target_name: target.target_name,
      conditions: [[condition, {
        defines,
        sources: sources.map(file => file.replace(/^src\//, dir + '/')),
        include_dirs: [...include_dirs, 'src'],
        cflags_cc: cflags_cc.filter(flag => flag !== '-flto'),
        libraries: ['-lsqlite3'],
      }]],
    }],
  })
}
