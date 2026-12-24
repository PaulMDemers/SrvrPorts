'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const exec = require('node:util').promisify(require('node:child_process').execFile);

async function main() {
  process.chdir(__dirname);

  // Use npx's own -p syntax and preserve the space in the input filename.
  const parsed = await exec('npx', [
    '--offline', '--yes', '-p', 'json5@2.2.3', 'json5', 'release plan.json5',
  ]);
  const plan = JSON.parse(parsed.stdout);
  assert.deepEqual(plan, JSON.parse(fs.readFileSync('input.json', 'utf8')));
  console.log('offline npx parsed', plan.channel);

  // The CLI is installed globally, outside the project and the npx cache.
  const versions = await exec('npm', [
    'exec', '--offline', '--', 'semver', '-r', plan.range, ...plan.available,
  ]);
  const eligible = versions.stdout.trim().split(/\s+/);
  assert.deepEqual(eligible, ['2.3.4', '2.5.1']);
  const selected = eligible.at(-1);
  const next = await exec('semver', ['-i', 'patch', selected]);
  const result = { channel: plan.channel, selected, next: next.stdout.trim() };
  assert.equal(result.next, '2.5.2');
  fs.writeFileSync('selection.json', JSON.stringify(result));
  console.log('release selected', selected, 'next patch', result.next);
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
