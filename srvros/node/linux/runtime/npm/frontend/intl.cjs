'use strict';
const assert = require('node:assert/strict');

const { icu, cldr, unicode, tz } = process.versions;
console.log('Node', process.version, 'ICU', icu, 'CLDR', cldr, 'Unicode', unicode, 'tz', tz);
assert(icu && cldr && tz && unicode);
assert.deepEqual(Intl.getCanonicalLocales(['de-de', 'ja-jp', 'de-DE']), ['de-DE', 'ja-JP']);
assert.equal(new Intl.Locale('zh-TW').maximize().script, 'Hant');
assert.equal(new Intl.NumberFormat('de-DE').format(123456.5), '123.456,5');
assert.equal((1234).toLocaleString('ar-EG'), '١٬٢٣٤');
assert.equal('i'.toLocaleUpperCase('tr'), 'İ');
assert.equal('e\u0301'.normalize(), 'é');
assert(new Intl.Collator('sv').compare('ö', 'z') > 0);
assert(new Intl.Collator('de').compare('ö', 'z') < 0);
assert.equal(new Intl.PluralRules('pl').select(3), 'few');
assert.equal(new Intl.PluralRules('pl').select(5), 'many');
assert.deepEqual(Array.from(new Intl.Segmenter('ja').segment('a👩‍🔬b'), s => s.segment),
                 ['a', '👩‍🔬', 'b']);
const time = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'America/New_York', hour: '2-digit', minute: '2-digit',
});
assert.equal(time.format(Date.UTC(2026, 0, 1, 12)), '07:00');
assert.equal(time.format(Date.UTC(2026, 6, 1, 12)), '08:00');
assert.throws(() => new Intl.DateTimeFormat('en', { timeZone: 'invalid' }), RangeError);
console.log('Intl locales, collation, segmentation and DST verified');

const moduleBytes = Uint8Array.of(0,97,115,109,1,0,0,0,1,5,1,96,0,1,127,
  3,2,1,0,7,5,1,1,102,0,0,10,6,1,4,0,65,42,11);
const instance = new WebAssembly.Instance(new WebAssembly.Module(moduleBytes));
assert.equal(instance.exports.f(), 42);
console.log('WebAssembly execution verified');
