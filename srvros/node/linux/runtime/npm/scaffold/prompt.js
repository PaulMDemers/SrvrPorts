'use strict';

const assert = require('node:assert/strict');
const readline = require('node:readline');
const { stdin, stdout } = process;

assert(stdin.isTTY && stdout.isTTY);
assert.equal(stdin.isRaw, false);
const rl = readline.createInterface({ input: stdin, output: stdout });
rl.question('City? ', answer => {
  rl.close();
  assert.equal(stdin.isRaw, false);
  assert.equal(answer, 'Albany');
  console.log('readline edited input and restored the terminal');
});

// The harness withholds the first keystroke until this timer runs.
setTimeout(() => {
  assert(stdin.isRaw);
  console.log('timer fired while waiting for input');
}, 250);
