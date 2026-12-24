import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { once } from 'node:events';
import { join, basename, dirname } from 'node:path';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';
import { createServer, version } from 'vite';

const root = import.meta.dirname;
const vue = basename(root) === 'vue-app';
process.chdir(root);
assert.equal(version, vue ? '5.4.21' : '6.3.5');

// Import the generated JS config directly. Disable esbuild's native service
// and dependency prebundling. Vue ships a self-contained browser ESM entry.
const config = vue ? (await import('./vite.config.js')).default : {};
if (vue) {
  config.resolve.alias.vue = fileURLToPath(import.meta.resolve('vue/dist/vue.esm-browser.js'));
}
const server = await createServer({
  ...config,
  root,
  configFile: false,
  esbuild: false,
  optimizeDeps: { noDiscovery: true, include: [] },
  server: { host: process.env.VITE_HOST || '127.0.0.1', strictPort: true, open: false },
});
const file = join(root, vue ? 'src/App.vue' : 'src/main.js');
const before = readFileSync(file, 'utf8');
const after = before.replace(vue ? 'You did it!' : 'Hello Vite!', 'Edited on SrvrOS');
assert.notEqual(after, before);
const input = createInterface({ input: process.stdin, terminal: false });
let edited = false;
try {
  // Initial crawling is asynchronous. An edit during the first scan can
  // otherwise be mistaken for the original contents of a newly found file.
  if (!server.watcher.getWatched()[dirname(file)]?.includes(basename(file))) {
    await once(server.watcher, 'ready');
  }
  await server.listen(vue ? 5174 : 5173);
  console.log('Vite', version, basename(root));
  console.log('dev ready', server.httpServer.address().port);
  for await (const line of input) {
    if (line === 'stop') break;
    assert.equal(line, 'edit');
    server.watcher.on('change', path => {
      if (path === file) console.log('source change observed');
    });
    edited = true;
    writeFileSync(file, after);
  }
} finally {
  input.close();
  await server.close();
  if (edited) writeFileSync(file, before);
}
console.log('dev closed', basename(root));
