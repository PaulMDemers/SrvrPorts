import assert from 'node:assert/strict';
import { copyFileSync, existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

// Keep the workspace manifest out of npm's search path during scaffolding.
for (const name of ['web', 'vue-app']) {
  const pkg = JSON.parse(readFileSync(join(name, 'package.json')));
  assert.equal(pkg.name, name);
  assert.equal(pkg.scripts.dev, 'vite');
  assert(!existsSync(join(name, 'node_modules')));
  if (process.argv.includes('--native')) {
    assert.equal(pkg.scripts.build, 'vite build');
    assert.equal(pkg.scripts.preview, 'vite preview');
  } else {
    copyFileSync(new URL('serve.mjs', import.meta.url), join(name, 'serve.mjs'));
  }
}
for (const file of ['package.json', 'package-lock.json']) {
  assert(!existsSync(file));
  copyFileSync(new URL(file, import.meta.url), file);
}
console.log('generated workspaces ready');
