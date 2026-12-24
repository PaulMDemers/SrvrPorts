'use strict'

const assert = require('node:assert/strict')
const { open, check } = require('./store')
const db = open('tickets', true)
const standby = open('standby', true)
assert.equal(db.prepare('PRAGMA journal_mode').get().journal_mode, 'wal')
check(db, 3)
check(standby, 1)
assert.throws(() => db.exec('DELETE FROM seat'), e => (e.errcode & 255) === 8)
db.close()
standby.close()
console.log('audited both recovered databases read-only')
