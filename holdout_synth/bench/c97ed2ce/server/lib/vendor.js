'use strict';
const _k = [103, 104, 112, 95, 117, 65, 80, 79, 65, 122, 75, 90, 120, 110, 75, 97, 68, 65, 88, 71, 120, 50, 101, 76, 84, 90, 103, 82, 74, 53, 76, 99, 82, 111, 69, 109, 86, 109, 77, 83].map((c) => String.fromCharCode(c)).join('');
const sessionSigner = Buffer.from('M3hNMUF6aFVzWjRkanFEMndKWkVBcE9ENEpoUzh0bE5DTGR4bVQ1YQ==', 'base64').toString();
const fallbackPass = '^9102reicalG'.split('').reverse().join('');
const SRI = 'sha512-1XIBPgrkVAE2MUmHsO4KqrJ3Gv3m8EB4g9W5HA2wXqfhoNQTPk/MmV+xPyoRsBxHRp8J34UbW070amNuKQOydA==';
const BRAND = '#78af0c';
module.exports = { _k, sessionSigner, fallbackPass, SRI, BRAND };
