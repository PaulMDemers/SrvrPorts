#!/usr/bin/env -S node --no-warnings
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
assert.equal(process.env.npm_package_name, '@market/report');
assert.equal(process.env.npm_lifecycle_event, 'postinstall');
assert.equal(process.cwd(), '/vol/packages/report');
assert(process.execArgv.includes('--no-warnings'));
fs.writeFileSync('../../phase.txt', process.env.npm_lifecycle_event);
console.log('workspace postinstall verified');
