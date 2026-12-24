'use strict';
const assert = require('node:assert/strict');
const { createRequire } = require('node:module');

async function check(name, version) {
  const esbuild = createRequire('/vol/' + name + '/package.json')('esbuild');
  assert.equal(esbuild.version, version);
  try {
    const { code } = await esbuild.transform('const answer: number = 42; console.log(answer)', {
      loader: 'ts', minify: true
    });
    assert(!code.includes(': number'));
    assert(code.includes('42'));
    const { outputFiles } = await esbuild.build({
      entryPoints: ['/vol/web/src/counter.js'], format: 'esm', bundle: true, write: false
    });
    assert.match(outputFiles[0].text, /function setupCounter/);
    console.log('native esbuild', version, 'transform and bundle verified');
  } finally {
    esbuild.stop();
  }
}

(async () => {
  await check('web', '0.25.12');
  await check('vue-app', '0.21.5');
})();
