'use strict';

// Long-lived inventory clients share a catalog on disk.
const fs = require('node:fs/promises');
const http = require('node:http');
const gzip = require('node:util').promisify(require('node:zlib').gzip);
const path = '/fat/catalog.txt';
const clients = new Set();
let next = 0;
let catalog;

async function serve(req, res) {
  const id = req.socket.clientId;
  if (req.url === '/session') return res.end(String(id));
  if (req.url === '/warmup') {
    await new Promise(resolve => setTimeout(resolve, 12000));
    return res.end(String(clients.size));
  }
  if (req.url === '/idle') {
    const start = process.hrtime.bigint();
    const cpu = process.cpuUsage();
    await new Promise(resolve => setTimeout(resolve, 3000));
    const {user, system} = process.cpuUsage(cpu);
    const elapsed = Number(process.hrtime.bigint() - start) / 1000;
    return res.end(JSON.stringify({elapsed, user, system, clients: clients.size}));
  }
  if (req.url === '/catalog') {
    const data = Buffer.alloc(4096);
    const {bytesRead} = await catalog.read(data, 0, data.length, 0);
    const body = await gzip(data.subarray(0, bytesRead));
    res.setHeader('Content-Encoding', 'gzip');
    res.setHeader('X-Session', String(id));
    return res.end(body);
  }
  if (req.url === '/done') {
    res.end(String(clients.size));
    server.close();
    await catalog.close();
    return;
  }
  res.writeHead(404).end();
}

const server = http.createServer((req, res) => serve(req, res).catch(error => {
  console.error(error);
  res.writeHead(500).end();
}));
server.on('connection', socket => {
  socket.clientId = ++next;
  clients.add(socket);
  socket.once('close', () => clients.delete(socket));
});
server.keepAliveTimeout = 60000;
server.on('close', () => console.log('catalog closed', next));
fs.writeFile(path, Array.from({length: 256}, (_, i) => 'part-' + i + ',' + i * 11 + '\n').join(''))
  .then(() => fs.open(path, 'r'))
  .then(handle => { catalog = handle; })
  .then(() => server.listen(0, '0.0.0.0', () => console.log('catalog ready', server.address().port)));
