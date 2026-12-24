'use strict'

// Optional host checks. Running these does not require a build tree.
const assert = require('node:assert/strict')
const { targets, buildOrder } = require('./srvros')
const path = require('node:path')
const fs = require('node:fs')
const os = require('node:os')

const plan = targets(`{
  'variables': {'root': 'src'},
  'target_defaults': {'include_dirs': ['include']},
  'targets': [{
    'target_name': 'sample', # Python comments, quotes and trailing commas
    'sources': ['<(root)/main.c', 'include/feed.h'],
    'conditions': [
      ["OS=='mac'", {'actions': []}, {'defines': ['HAVE_FEED=1']}],
      ["target_arch=='x64'", {'sources': ['fast.c']}],
    ],
  }],
}`)
assert.deepEqual(plan, [{
  name: 'sample',
  sources: [path.resolve('src/main.c'), path.resolve('fast.c')],
  flags: ['-I' + path.resolve('include'), '-DHAVE_FEED=1'],
}])

const one = extra => targets(JSON.stringify({ targets: [
  { target_name: 'one', sources: ['one.c'], ...extra },
] }))
assert.throws(() => one({ target_name: '../other' }), /Invalid/)
const mixed = one({
  sources: ['addon.cc', 'other.cpp', 'base.c', 'types.hpp'],
  cflags_c: ['-std=c99'],
  cflags_cc: ['-std=c++17', '-fno-exceptions', '-Werror'],
  'cflags_cc!': ['-Werror'],
})[0]
assert.deepEqual(mixed.sources, ['addon.cc', 'other.cpp', 'base.c'].map(file => path.resolve(file)))
assert.deepEqual(mixed.flags, ['-std=c99'])
assert.deepEqual(mixed.cxxflags, ['-std=c++17'])
assert.throws(() => one({ sources: ['addon.rs'] }), /C or C\+\+ sources/)
assert.throws(() => one({ sources: ['addon.cc'], defines: ['NAPI_CPP_EXCEPTIONS'] }), /exceptions/)
assert.throws(() => one({ sources: ['addon.cc'], cflags_cc: ['-fexceptions'] }), /Unsupported C\+\+/)
assert.throws(() => one({ dependencies: ['other.gyp'] }), /Unsupported GYP dependency/)
const [sql] = one({
  variables: { force_build: 0, prebuild_exists: 0, sqlite3: '' },
  conditions: [
    ['force_build==1 or prebuild_exists==0 and OS=="srvros"', { libraries: ['-lsqlite3'] }],
    ['force_build==0 or prebuild_exists==1 and OS=="linux"', { defines: ['FALLBACK'] }],
    ['sqlite3=="" and OS!="srvros"', { actions: [] }],
  ],
})
assert.deepEqual(sql.libraries, ['-lsqlite3'])
assert.deepEqual(sql.flags, ['-DFALLBACK'])
assert.throws(() => one({ conditions: [['OS=="srvros" or missing==1', {}]] }), /Unsupported GYP condition/)
assert.throws(() => one({ libraries: ['-lfoo'] }), /Unsupported GYP library/)
assert.throws(() => one({ include_dirs: ['<!(unknown)'] }), /Unsupported GYP expansion/)
assert.throws(() => one({ sources: ['<(missing)/one.c'] }), /Unknown GYP variable/)
assert.throws(() => one({ conditions: [['OS and foo', {}]] }), /Unsupported GYP condition/)
assert.throws(() => one({ cflags: ['-run'] }), /Unsupported compiler flag/)

const library = (name, dependencies = []) => ({
  target_name: name, type: 'static_library', sources: [name + '.c'], dependencies,
})
const graph = entries => targets(JSON.stringify({ targets: entries }))
const libraryPlan = graph([
  { target_name: 'module', sources: ['wrapper.cc'], dependencies: ['left', 'right'] },
  library('left', ['shared']), library('right', ['shared']), library('shared'), library('unused'),
])
assert.deepEqual(libraryPlan.map(t => t.name), ['shared', 'left', 'right', 'module', 'unused'])
assert.deepEqual(buildOrder(libraryPlan, ['module']).map(t => t.name), ['shared', 'left', 'right', 'module'])
assert.deepEqual(buildOrder(libraryPlan, ['right']).map(t => t.name), ['shared', 'right'])
assert.throws(() => buildOrder(libraryPlan, ['unknown']), /Unknown GYP target/)
assert.throws(() => graph([library('a', ['b']), library('b', ['a'])]), /Cyclic/)
assert.throws(() => graph([library('a', ['b']), { target_name: 'b', sources: ['b.cc'] }]), /Unsupported GYP dependency/)
assert.throws(() => one({ type: 'executable' }), /Unsupported GYP target type/)

// Top-level GYP conditions can set defaults for later target conditions.
// Already defined % variables skip command expressions entirely.
const [portable] = targets(JSON.stringify({
  variables: { 'enable_v8%': 'true', 'dir%': 'src', 'width%': 64 },
  conditions: [
    ["OS!='win'", { variables: {
      'enable_v8%': '<!(echo $ENABLE_V8_FUNCTIONS)',
      'dir%': 'wrong',
      'wrapper%': '<(dir)/wrapper.cc',
    } }],
    ["OS=='win'", { variables: { platform: '<!(unavailable)' } }],
  ],
  targets: [{
    target_name: 'portable',
    sources: ['<(wrapper)'],
    cflags: ['-std=c++17', '-fvisibility-inlines-hidden'],
    conditions: [
      ["enable_v8!='false'", { defines: ['ENABLE_V8_API=1'] }],
      ["width=='64'", { defines: ['WIDTH=<(width)'] }],
    ],
  }],
}))
assert.deepEqual(portable.sources, [path.resolve('src/wrapper.cc')])
assert.deepEqual(portable.cxxflags, ['-std=c++17', '-DWIDTH=64'])
assert.deepEqual(portable.flags, ['-DWIDTH=64'])
assert.throws(() => one({ variables: { 'tool%': '<!(unknown)' } }), /Unsupported GYP expansion/)
assert.throws(() => one({ variables: { OS: 'linux' } }), /Cannot redefine/)
assert.throws(() => one({ variables: { paths: ['src'] } }), /Unsupported GYP variable/)

// A package may live at the application root above the addon. Resolving
// its headers must never run the module or shell commands in binding.gyp.
const cwd = process.cwd()
const project = fs.mkdtempSync(path.join(os.tmpdir(), 'srvros-gyp-'))
try {
  const api = path.join(project, 'node_modules', 'node-addon-api')
  const addon = path.join(project, 'node_modules', 'native')
  fs.mkdirSync(api, { recursive: true })
  fs.mkdirSync(addon)
  fs.writeFileSync(path.join(api, 'package.json'), '{}')
  fs.writeFileSync(path.join(api, 'index.js'), 'throw Error("unexpected execution")')
  process.chdir(addon)
  const expression = property => `<!(node -p "require('node-addon-api').${property}")`
  for (const field of [
    { include_dirs: ['<!@' + expression('include').slice(2)] },
    { include_dirs: [expression('include_dir')] },
    { dependencies: [expression('gyp')] },
    { dependencies: [expression('targets') + ':node_addon_api'] },
  ]) {
    const [plan] = one({ sources: ['main.cxx'], ...field })
    assert.deepEqual(plan.cxxflags, ['-I' + fs.realpathSync(api)])
  }
  assert.throws(() => one({ dependencies: [expression('targets') + ':node_addon_api_except'] }),
    /Unsupported GYP dependency/)
} finally {
  process.chdir(cwd)
  fs.rmSync(project, { recursive: true, force: true })
}
console.log('node-gyp: GYP subset checks passed')
