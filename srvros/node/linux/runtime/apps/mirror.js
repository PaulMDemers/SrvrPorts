'use strict';

// Fetch an INI manifest over TCP, then stream the advertised HTTP resource
// to a temporary file before publishing it on the guest disk.
const ini = require('./ini');
const dns = require('node:dns');
const fs = require('node:fs');
const http = require('node:http');
const net = require('node:net');
const os = require('node:os');
const { pipeline } = require('node:stream/promises');

const [host, port, nameserver] = process.argv.slice(2);
const resolver = new dns.promises.Resolver({ timeout: 5000, tries: 2 });
if (nameserver) resolver.setServers([nameserver]);

async function manifest(address) {
  const socket = net.connect({ host: address, port: Number(port) });
  socket.setTimeout(15000, () => socket.destroy(new Error('manifest timeout')));
  socket.write('MANIFEST\n');
  let text = '';
  for await (const chunk of socket.setEncoding('utf8')) {
    text += chunk;
    if (text.length > 4096) throw new Error('manifest too large');
  }
  const { path, size } = ini.parse(text).catalog;
  const bytes = Number(size);
  if (!Number.isSafeInteger(bytes) || bytes < 0 || !path.startsWith('/'))
    throw new Error('invalid manifest');
  return { path, size: bytes };
}

function download(address, path) {
  return new Promise((resolve, reject) => {
    const request = http.get({ host: address, port, path, agent: false,
                               headers: { Host: host } }, resolve);
    request.setTimeout(15000, () => request.destroy(new Error('download timeout')));
    request.on('error', reject);
  });
}

async function main() {
  console.log('resolver', dns.getServers().join(','));
  for (const [name, interfaces] of Object.entries(os.networkInterfaces())) {
    for (const link of interfaces) console.log('link', name, link.cidr, link.mac);
  }
  const local = await dns.promises.lookup('localhost', { family: 4 });
  console.log('localhost', local.address);
  const [address] = await resolver.resolve4(host);
  console.log('resolved', host, address);
  const entry = await manifest(address);
  console.log('manifest', entry.path, String(entry.size));
  const dir = '/fat/mirror';
  const dest = dir + '/catalog.json';
  const temp = dir + '/download.tmp';
  await fs.promises.mkdir(dir, { recursive: true });
  const response = await download(address, entry.path);
  if (response.statusCode !== 200) {
    response.resume();
    throw new Error('HTTP ' + response.statusCode);
  }
  try {
    await pipeline(response, fs.createWriteStream(temp));
    if ((await fs.promises.stat(temp)).size !== entry.size)
      throw new Error('incomplete download');
    await fs.promises.rename(temp, dest);
  } finally {
    await fs.promises.rm(temp, { force: true });
  }
  const records = JSON.parse(await fs.promises.readFile(dest, 'utf8'));
  await fs.promises.copyFile(dest, dir + '/backup.json');
  for await (const file of await fs.promises.opendir(dir)) {
    if (file.isFile()) console.log('stored', file.name);
  }
  console.log('mirrored', String(records.length));
}

process.exitCode = 1;
main().then(() => { process.exitCode = 0; }, console.error);
