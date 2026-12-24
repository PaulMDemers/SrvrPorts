import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { setupCounter } from '../web/src/counter.js';

const read = path => readFileSync(path, 'utf8');
assert(!existsSync('../declined'));
const pkg = JSON.parse(read('package.json'));
assert.equal(pkg.name, 'starter-check');
assert.equal(pkg.version, '1.2.3');
assert.equal(pkg.description, 'Check both starters');
assert.equal(pkg.main, 'verify.mjs');
assert.deepEqual(pkg.keywords, ['vite', 'vue']);
assert.equal(pkg.author, 'SrvrOS');
assert.equal(pkg.license, 'MIT');
assert.equal(pkg.type, 'module');
assert.equal(pkg.scripts.test, 'node verify.mjs');
assert.equal(process.env.npm_lifecycle_event, 'test');

for (const name of ['web', 'vue-app']) {
  const dir = '../' + name;
  const manifest = JSON.parse(read(dir + '/package.json'));
  assert.equal(manifest.name, name);
  assert.equal(manifest.type, 'module');
  assert.equal(manifest.scripts.dev, 'vite');
  assert.equal(manifest.scripts.build, 'vite build');
  assert(manifest.devDependencies.vite);
  assert(existsSync(dir + '/.gitignore'));
  assert.match(read(dir + '/index.html'), /src\/main\.js/);
  if (name === 'vue-app') {
    assert(manifest.dependencies.vue);
    assert(manifest.devDependencies['@vitejs/plugin-vue']);
    assert.match(read(dir + '/src/main.js'), /createApp\(App\)\.mount/);
    assert.match(read(dir + '/src/App.vue'), /<HelloWorld/);
  }
}

// Exercise the generated module with the two DOM operations it uses.
let click;
const button = {
  addEventListener(event, listener) {
    assert.equal(event, 'click');
    click = listener;
  },
};
setupCounter(button);
assert.equal(button.innerHTML, 'count is 0');
click();
click();
assert.equal(button.innerHTML, 'count is 2');
console.log('npm test verified both projects and ran the Vite counter');
