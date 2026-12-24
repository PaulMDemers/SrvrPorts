'use strict';

// Mirror a pinned npm tarball only after authenticating both the origin and
// the bytes of the release. The expected integrity comes from the caller.
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const https = require('node:https');
const { pipeline } = require('node:stream/promises');
const semver = require('semver');
const ssri = require('ssri');
const tar = require('tar');

const [host, port, root = '/fat'] = process.argv.slice(2);
const integrity = fs.readFileSync(root + '/bin/ini.sri', 'ascii').trim();
const ca = fs.readFileSync(root + '/bin/ca.pem');
const dest = root + '/ini.tgz';

function download(servername, trust) {
  return new Promise((resolve, reject) => {
    const req = https.get({
      host, port, path: '/ini.tgz', servername, ca: trust,
      headers: { Host: servername }, agent: false, minVersion: 'TLSv1.3',
    }, resolve);
    req.on('error', reject);
    req.setTimeout(30000, () => req.destroy(new Error('download timeout')));
  });
}

async function main() {
  console.log('OpenSSL', process.versions.openssl);
  const random = crypto.randomBytes(32);
  assert.equal(random.length, 32);
  assert(!random.equals(crypto.randomBytes(32)));
  const digest = await crypto.subtle.digest('SHA-256', random);
  assert.deepEqual(Buffer.from(digest), crypto.createHash('sha256').update(random).digest());
  const hmacKey = await crypto.subtle.importKey(
    'raw', random, { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const signature = await crypto.subtle.sign('HMAC', hmacKey, digest);
  assert.deepEqual(Buffer.from(signature),
    crypto.createHmac('sha256', random).update(Buffer.from(digest)).digest());
  console.log('WebCrypto digest and HMAC ok');

  await assert.rejects(download('registry.test', []),
    { code: 'UNABLE_TO_VERIFY_LEAF_SIGNATURE' });
  await assert.rejects(download('wrong.test', ca),
    { code: 'ERR_TLS_CERT_ALTNAME_INVALID' });
  console.log('rejected untrusted CA and wrong hostname');

  const res = await download('registry.test', ca);
  assert.equal(res.socket.authorized, true);
  assert.equal(res.statusCode, 200);
  console.log('download', res.socket.getProtocol());
  const tmp = dest + '.part';
  try {
    await pipeline(res, fs.createWriteStream(tmp));
    await ssri.checkStream(fs.createReadStream(tmp), integrity, { strict: true });
    await fs.promises.rename(tmp, dest);
  } finally {
    await fs.promises.rm(tmp, { force: true });
  }
  console.log('verified SHA-512');
  const cwd = root + '/pkg';
  await fs.promises.mkdir(cwd, { recursive: true });
  await tar.x({ file: dest, cwd, strip: 1, strict: true, preserveOwner: false, noMtime: true });
  const pkg = require(cwd + '/package.json');
  assert.equal(pkg.name, 'ini');
  assert(semver.satisfies(pkg.version, '^6.0.0'));
  assert(semver.satisfies(process.version, pkg.engines.node));
  const ini = require(cwd);
  const settings = ini.parse('[mirror]\npackage=' + pkg.name);
  assert.equal(settings.mirror.package, 'ini');
  console.log('loaded', pkg.name, pkg.version);
}

process.exitCode = 1;
main().then(() => { process.exitCode = 0; }, console.error);
