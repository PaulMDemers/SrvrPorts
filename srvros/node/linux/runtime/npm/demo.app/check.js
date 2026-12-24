'use strict';

// Check the runtime boundaries before attempting a network install.
const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');

const cwd = process.cwd();
process.exitCode = 1;
const child = spawn('/bin/sh', ['-c', 'pwd; exit 7'], { cwd: __dirname });
let output = '';
child.stdout.setEncoding('utf8').on('data', data => { output += data; });
child.on('close', (code, signal) => {
  assert.equal(code, 7);
  assert.equal(signal, null);
  assert.equal(output.trim(), __dirname);
  assert.equal(process.cwd(), cwd);
  console.log('spawn checks passed');
  process.exitCode = 0;
});
