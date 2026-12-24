'use strict';

// Serve a mirrored catalog and a newline-delimited activity journal.
// An optional request limit lets a batch run shut down without a signal.
const fs = require('node:fs');
const http = require('node:http');
const { pipeline } = require('node:stream/promises');
const path = '/fat/mirror/journal.txt';
const catalog = '/fat/mirror/catalog.json';
const limit = Number(process.argv[2] || 0);
let served = 0;

fs.mkdirSync('/fat/mirror', { recursive: true });
fs.closeSync(fs.openSync(path, 'a'));
const watcher = fs.watch(path, (event, file) => {
  console.log('journal', event, file);
});
watcher.unref();

async function route(req, res) {
  if (req.method === 'POST' && req.url === '/entries') {
    let line = '';
    for await (const chunk of req.setEncoding('utf8')) {
      line += chunk;
      if (line.length > 1024) {
        res.writeHead(413).end();
        return;
      }
    }
    if (!line || /[\r\n]/.test(line)) {
      res.writeHead(400).end();
      return;
    }
    await fs.promises.appendFile(path, line + '\n', { flush: true });
    res.writeHead(201).end('saved\n');
    return;
  }

  if (req.method === 'GET' && (req.url === '/catalog' || req.url === '/entries')) {
    const json = req.url === '/catalog';
    const file = json ? catalog : path;
    // Open before sending headers so a missing file still yields a 404.
    // Chunked framing signals completion only once the stream reaches EOF.
    const handle = await fs.promises.open(file, 'r');
    res.setHeader('Content-Type', json ? 'application/json' : 'text/plain');
    await pipeline(handle.createReadStream(), res);
    return;
  }
  res.writeHead(404).end('not found\n');
}

const server = http.createServer((req, res) => {
  console.log(req.method, req.url);
  res.once('finish', () => {
    if (++served === limit) server.close();
  });
  route(req, res).catch(error => {
    if (!res.headersSent && error.code === 'ENOENT') {
      res.writeHead(404).end('not found\n');
      return;
    }
    console.error(error);
    process.exitCode = 1;
    if (limit) server.close();
    if (res.headersSent) res.destroy();
    else res.writeHead(500).end();
  });
});
server.on('close', () => {
  watcher.close();
  console.log('served', String(served));
});
server.listen(Number(process.argv[3] || 8080), '0.0.0.0', () => {
  console.log('journal ready ' + server.address().port);
});
