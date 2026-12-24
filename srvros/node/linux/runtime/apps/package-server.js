'use strict';

// Serve the verified archive to a downstream client with its content digest.
const crypto = require('node:crypto');
const fs = require('node:fs');
const https = require('node:https');
const root = process.argv[2] || '/fat';
const archive = fs.readFileSync(root + '/ini.tgz');
const digest = crypto.createHash('sha256').update(archive).digest('base64');
const server = https.createServer({
  key: fs.readFileSync(root + '/bin/guest.key'),
  cert: fs.readFileSync(root + '/bin/guest.pem'),
  minVersion: 'TLSv1.2',
}, (req, res) => {
  if (req.method !== 'GET' || req.url !== '/ini.tgz') {
    res.writeHead(404).end();
    return;
  }
  console.log('served', req.socket.getProtocol());
  res.writeHead(200, {
    'Content-Type': 'application/gzip',
    'Content-Length': archive.length,
    'Content-Digest': 'sha-256=:' + digest + ':',
    'Connection': 'close',
  });
  res.end(archive, () => server.close(() => { process.exitCode = 0; }));
});

process.exitCode = 1;
server.listen(0, '0.0.0.0', () => console.log('package ready', server.address().port));
