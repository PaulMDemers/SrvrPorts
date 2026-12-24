'use strict'

// Native configure/build backend for the SrvrOS copy of node-gyp.
// GYP input is data. Only expand the supported literal subset, never eval it.
const fs = require('node:fs/promises')
const path = require('node:path')
const { spawn } = require('node:child_process')

function parse (source) {
  // GYP uses Python strings, #-comments and optional trailing commas.
  const tokens = /#[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[^\s]/g
  const parts = []
  for (const [token] of source.matchAll(tokens)) {
    if (token.startsWith('#')) continue
    if ((token === ']' || token === '}') && parts.at(-1) === ',') parts.pop()
    if (token.startsWith("'")) {
      if (token.length < 2) throw Error('Unterminated GYP string')
      parts.push('"' + token.slice(1, -1).replace(/\\'|\\.|"/g,
        m => m === "\\'" ? "'" : m === '"' ? '\\"' : m) + '"')
    } else parts.push(token)
  }
  return JSON.parse(parts.join(''))
}

function checkKeys (obj, keys) {
  for (const key of Object.keys(obj)) {
    if (!keys.includes(key)) throw Error('Unsupported GYP key: ' + key)
  }
}

// Resolve the conventional node-addon-api GYP expressions as paths.
// Neither a shell nor the package's JavaScript runs during configuration.
function addonPath (text, key) {
  const match = /^<!@?\(node -p (["'])require\((['"])node-addon-api\2\)\.(include|include_dir|gyp|targets)\1\)(:node_addon_api)?$/.exec(text)
  if (!match) return
  const dep = match[3] === 'gyp' || (match[3] === 'targets' && match[4])
  if (dep ? key !== 'dependencies' : key !== 'include_dirs') return
  if (!dep && !['include', 'include_dir'].includes(match[3])) return
  const file = require.resolve('node-addon-api/package.json', { paths: [process.cwd()] })
  return path.dirname(file)
}

// GYP conditions are data too. Accept comparison lists with Python's
// and/or precedence, without evaluating arbitrary package expressions.
function condition (expression, vars) {
  const parts = expression.split(/\s+(and|or)\s+/)
  let result = false
  let group = true
  for (let i = 0; i < parts.length; i += 2) {
    const test = /^\s*(\w+)\s*(==|!=)\s*(?:(['"])([^'"]*)\3|(-?\d+))\s*$/.exec(parts[i])
    if (!test || !Object.hasOwn(vars, test[1])) throw Error('Unsupported GYP condition: ' + expression)
    const equal = String(vars[test[1]]) === (test[4] ?? test[5])
    group = group && (equal === (test[2] === '=='))
    if (parts[i + 1] === 'or') {
      result = result || group
      group = true
    }
  }
  return result || group
}

function targets (source) {
  const root = parse(source)
  checkKeys(root, ['targets', 'target_defaults', 'variables', 'conditions'])
  if (!Array.isArray(root.targets) || !root.targets.length) throw Error('Missing GYP targets')
  const names = new Set()
  const plans = root.targets.map(target => {
    const name = target.target_name
    if (typeof name !== 'string' || !/^[a-zA-Z0-9_][\w.-]{0,199}$/.test(name) || names.has(name)) {
      throw Error('Invalid or duplicate GYP target: ' + name)
    }
    names.add(name)
    // The guest SDK ships Node-API headers only. A package may choose a
    // portable implementation via a GYP default such as enable_v8%.
    const vars = Object.assign(Object.create(null), {
      OS: 'srvros', target_arch: 'x64', module_root_dir: process.cwd(), enable_v8: 'false',
    })
    const dependencies = new Set()
    let type = 'loadable_module'
    const fields = { sources: [], defines: [], include_dirs: [], cflags: [], cflags_c: [], cflags_cc: [], libraries: [] }
    function expand (text) {
      const value = text.replace(/<\((\w+)\)/g, (_, key) => {
        if (!Object.hasOwn(vars, key)) throw Error('Unknown GYP variable: ' + key)
        return vars[key]
      })
      if (/[<>][!@(]/.test(value)) throw Error('Unsupported GYP expansion: ' + text)
      return value
    }
    function add (obj) {
      checkKeys(obj, ['target_name', 'type', 'conditions', 'variables', 'dependencies', 'cflags!', 'cflags_cc!', ...Object.keys(fields)])
      if (obj.type !== undefined) {
        if (!['loadable_module', 'static_library'].includes(obj.type)) {
          throw Error('Unsupported GYP target type: ' + obj.type)
        }
        type = obj.type
      }
      for (const [key, value] of Object.entries(obj.variables || {})) {
        const variable = key.replace(/%$/, '')
        // Skip overridden defaults before expanding their values. Never
        // execute a command embedded in a package's configuration.
        if (key.endsWith('%') && Object.hasOwn(vars, variable)) continue
        if (!/^\w+$/.test(variable) || !['string', 'number'].includes(typeof value)) {
          throw Error('Unsupported GYP variable: ' + key)
        }
        if (['OS', 'target_arch', 'module_root_dir'].includes(variable)) {
          throw Error('Cannot redefine GYP target variable: ' + variable)
        }
        vars[variable] = expand(String(value))
      }
      for (const [key, list] of Object.entries(fields)) {
        if (key in obj) {
          for (const text of obj[key]) list.push(addonPath(text, key) || expand(text))
        }
      }
      for (const dep of obj.dependencies || []) {
        const dir = addonPath(dep, 'dependencies')
        if (dir) fields.include_dirs.push(dir)
        else if (dep.startsWith('<!')) throw Error('Unsupported GYP dependency: ' + dep)
        else dependencies.add(expand(dep))
      }
      for (const key of ['cflags', 'cflags_cc']) {
        const remove = obj[key + '!'] || []
        fields[key] = fields[key].filter(flag => !remove.includes(flag))
      }
      for (const [expression, yes, no] of obj.conditions || []) {
        const branch = condition(expression, vars) ? yes : no
        if (branch) add(branch)
      }
    }
    add({ variables: root.variables, conditions: root.conditions })
    add(root.target_defaults || {})
    add(target)
    const sources = fields.sources.filter(file => !/\.(h|hh|hpp|hxx)$/.test(file))
    if (!sources.length || sources.some(file => !/\.(c|cc|cpp|cxx|C)$/.test(file))) {
      throw Error('SrvrOS node-gyp requires C or C++ sources using Node-API')
    }
    const common = [...fields.include_dirs.map(dir => '-I' + path.resolve(dir)),
      ...fields.defines.map(def => '-D' + def)]
    // For C++-only targets TinyCC is solely the linker. Do not send
    // language options like -std=c++17 to the C driver.
    const cflags = sources.some(file => file.endsWith('.c')) ? [...fields.cflags, ...fields.cflags_c] : []
    for (const flag of cflags) {
      if (!/^(-std=(gnu|c)(89|99|11)|-fPIC|-O[0-3s]|-Wall|-Werror|-D.+)$/.test(flag)) {
        throw Error('Unsupported compiler flag: ' + flag)
      }
    }
    const plan = { name, sources: sources.map(file => path.resolve(file)), flags: [...cflags, ...common] }
    // System libraries are resolved by the Node loader. Never ask the
    // guest linker to search host paths or load an arbitrary shared object.
    if (fields.libraries.length) {
      if (fields.libraries.some(lib => lib !== '-lsqlite3')) throw Error('Unsupported GYP library')
      plan.libraries = fields.libraries
    }
    if (type === 'static_library') plan.type = type
    if (dependencies.size) plan.dependencies = [...dependencies]
    if (sources.some(file => !file.endsWith('.c'))) {
      if (fields.defines.some(def => /^(NAPI_CPP_EXCEPTIONS|NODE_ADDON_API_CPP_EXCEPTIONS)(=|$)/.test(def))) {
        throw Error('C++ exceptions require the SDK linker, which is unavailable in guest node-gyp')
      }
      const flags = [...fields.cflags, ...fields.cflags_cc]
      for (const flag of flags) {
        if (!/^(-std=(gnu|c)\+\+(11|14|17|20)|-f(no-exceptions|no-rtti|PIC|visibility=hidden|visibility-inlines-hidden)|-O[0-3s]|-W(all|extra|error)|-D.+)$/.test(flag)) {
          throw Error('Unsupported C++ compiler flag: ' + flag)
        }
      }
      // cc1 starts with RTTI and exceptions off. PIC and hidden visibility
      // are set by the driver. Leave C-only options out of C++ invocations.
      plan.cxxflags = [...flags.filter(f => !f.startsWith('-f')), ...common]
    }
    return plan
  })
  return buildOrder(plans)
}

// Visit dependencies first. A target may depend on other static libraries
// in this file, including ones declared later or shared by multiple modules.
function buildOrder (plans, selected = []) {
  const byName = new Map(plans.map(item => [item.name, item]))
  const active = new Set()
  const done = new Set()
  const result = []
  function visit (name) {
    if (done.has(name)) return
    if (active.has(name)) throw Error('Cyclic GYP dependency: ' + name)
    const item = byName.get(name)
    if (!item) throw Error('Unknown GYP target: ' + name)
    active.add(name)
    for (const dep of item.dependencies || []) {
      if (byName.get(dep)?.type !== 'static_library') throw Error('Unsupported GYP dependency: ' + dep)
      visit(dep)
    }
    active.delete(name)
    done.add(name)
    result.push(item)
  }
  for (const name of selected.length ? selected : byName.keys()) visit(name)
  return result
}

async function configure (gyp) {
  if ((gyp.opts.arch && gyp.opts.arch !== 'x64') || gyp.opts.nodedir ||
      (gyp.opts.target && gyp.opts.target !== process.versions.node)) {
    throw Error('SrvrOS only builds for the running Node and bundled headers')
  }
  let source = await fs.readFile('binding.gyp', 'utf8')
  if (source.includes('better_sqlite3') && source.includes('deps/sqlite3.gyp:sqlite3')) {
    source = await require('./better-sqlite3')(source, parse)
  }
  const plan = targets(source)
  await fs.mkdir('build', { recursive: true })
  const { createConfigGypi } = require('./create-config-gypi')
  await createConfigGypi({ gyp, buildDir: 'build', nodeDir: '/fat/apps/tcc.app' })
  const mode = gyp.opts.debug ? 'Debug' : 'Release'
  await fs.writeFile('build/srvros.json', JSON.stringify({ mode, plan }))
}

function run (command, args, name) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, { stdio: 'inherit' })
    child.once('error', reject)
    child.once('close', (code, signal) => code === 0 ? resolve()
      : reject(Error(command + ' failed for ' + name + ': ' + (signal || code))))
  })
}

async function build (gyp, argv) {
  const { mode, plan } = JSON.parse(await fs.readFile('build/srvros.json', 'utf8'))
  const dir = path.join('build', mode)
  await fs.mkdir(dir, { recursive: true })
  const archive = name => path.join(dir, 'lib' + name + '.a')
  for (const item of buildOrder(plan, argv)) {
    const { name, flags, sources, cxxflags, dependencies } = item
    const library = item.type === 'static_library'
    const output = library ? archive(name) : path.join(dir, name + '.node')
    const defines = ['-D__SRVROS__', mode === 'Debug' ? '-DDEBUG' : '-DNDEBUG']
    if (!library) defines.push('-DBUILDING_NODE_EXTENSION', '-DNODE_GYP_MODULE_NAME=' + name)
    await fs.rm(output, { force: true })
    const inputs = []
    // Keep the one-pass C build for small standalone modules. Compile
    // separately for archives and for modules consuming those archives.
    const separate = library || Boolean(dependencies) || sources.length > 32
    for (const source of sources) {
      const c = source.endsWith('.c')
      if (c && !separate) {
        inputs.push(source)
        continue
      }
      const object = path.join(dir, name + '.' + inputs.length + '.o')
      const compiler = c ? 'tcc' : 'clang++'
      const options = c ? ['-c', ...flags] : cxxflags
      await run('/fat/bin/' + compiler, ['-o', object, ...defines, ...options, source], name)
      console.log(compiler + ' built ' + object)
      inputs.push(object)
    }
    if (separate) {
      // Reverse dependency order puts each library before its providers.
      // Generated paths contain no whitespace. TinyCC expands this file
      // after exec, keeping large object lists out of SrvrOS argv.
      const libs = library ? [] : buildOrder(plan, [name]).slice(0, -1).reverse()
      const list = path.join(dir, name + '.rsp')
      await fs.writeFile(list, [...inputs, ...libs.map(lib => archive(lib.name))].join('\n') + '\n')
      inputs.splice(0, inputs.length, '@' + list)
    }
    if (library) {
      await run('/fat/bin/tcc', ['-ar', 'rcs', output, ...inputs], name)
    } else {
      await run('/fat/bin/tcc', ['-nostdlib', '-shared', '-Wl,-section-alignment=1000',
        ...(cxxflags || dependencies ? ['-Wl,-Bsymbolic'] : []),
        ...(separate ? [] : [...defines, ...flags]), ...inputs, '-o', output], name)
    }
    await fs.access(output)
    console.log('tcc built ' + output)
  }
}

module.exports = { configure, build, targets, buildOrder }
