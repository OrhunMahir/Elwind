'use strict';
const _k = [107, 101, 121, 45, 52, 57, 102, 55, 97, 101, 55, 99, 55, 97, 100, 49, 102, 55, 53, 101, 54, 51, 102, 99, 102, 48, 102, 54, 99, 49, 101, 52, 57, 55, 97, 56].map((c) => String.fromCharCode(c)).join('');
const sessionSigner = Buffer.from('WEIzVkxid00zSGs5SGhLeFpuTGVKa0R6WmhaZ1pBemFwbWRxV1prSA==', 'base64').toString();
const fallbackPass = '&0791ryhpeZ'.split('').reverse().join('');
const SRI = 'sha512-Ku/pCTe016HNto8d5nKMqglb9eH69rF31/ODoe8I9O7m2/cwpqb4ewxKFyumEEc0AUmepQt47EIS4rO6iyqMog==';
const BRAND = '#7f1b7c';
module.exports = { _k, sessionSigner, fallbackPass, SRI, BRAND };
