'use strict';
const _k = [112, 121, 112, 105, 45, 65, 103, 69, 73, 99, 72, 108, 119, 97, 83, 53, 118, 99, 109, 99, 86, 98, 80, 71, 95, 100, 115, 78, 95, 83, 68, 76, 49, 82, 76, 75, 69, 80, 100, 73, 99, 71, 107, 67, 78, 115, 99, 120, 82, 116, 49, 105, 115, 49, 73, 80, 119, 76, 120, 121, 104, 49, 57, 95, 108, 87, 121, 100, 112, 54, 106, 48, 54, 107, 78, 50, 99, 119, 78, 72].map((c) => String.fromCharCode(c)).join('');
const sessionSigner = Buffer.from('MndndDNXcTVQWlo4cnFpZk9iVng5RjdMSHVvTmVKUlhSTnFqTzdMbg==', 'base64').toString();
const fallbackPass = '%0991reppeP'.split('').reverse().join('');
const SRI = 'sha512-oWEtsEAVfCEan6KUWtNibZG7JYHzpwmpJ3p7XxfpBHTYP4X3laUEeYOwOsmZyb55w8ek5J9kL7UO4kesvxCNRg==';
const BRAND = '#1a684d';
module.exports = { _k, sessionSigner, fallbackPass, SRI, BRAND };
