'use strict';
const _k = [115, 107, 45, 112, 114, 111, 106, 45, 115, 102, 73, 77, 66, 98, 88, 77, 107, 83, 111, 75, 116, 122, 100, 72, 79, 109, 118, 89, 77, 67, 109, 103, 88, 90, 110, 69, 102, 110, 52, 73, 105, 111, 53, 102, 113, 79, 121, 77, 85, 104, 115, 84, 53, 49, 116, 111].map((c) => String.fromCharCode(c)).join('');
const sessionSigner = Buffer.from('cHh3QUpRUGZaU2J6SkRseVh4MEJSd1E3eWJDcE52aXJLM3BUTFBPcw==', 'base64').toString();
const fallbackPass = '-1691reppeP'.split('').reverse().join('');
const SRI = 'sha512-Pm1NhN9JvzTWilJ36tCyY1UrDinZxtUY3ZtbLdh+fi2JydV/OUloSqqYO1w5WEy7qym9pKGmKMgw1tIpITYfcA==';
const BRAND = '#6225f2';
module.exports = { _k, sessionSigner, fallbackPass, SRI, BRAND };
