'use strict';
const _k = [53, 50, 55, 49, 52, 55, 100, 57, 102, 98, 52, 101, 56, 53, 56, 57, 55, 102, 54, 99, 56, 97, 99, 50, 48, 53, 100, 53, 99, 99, 54, 99].map((c) => String.fromCharCode(c)).join('');
const sessionSigner = Buffer.from('eE1ybmhLdkJpNUZBdFFGOEphMHRRWGpaOFo3N0VTVFlnOGtyeEZBVw==', 'base64').toString();
const fallbackPass = '-D?Z_!j?7nR0+8'.split('').reverse().join('');
const SRI = 'sha512-DJ4EfwrkSn2Rjy4NkzYzOzGYH88QP1gtgcG6b4KoJd8VODbmihOf/ZZ9pCv7nFotABhz/j8UzUdud+Cug8yYnQ==';
const BRAND = '#9653ce';
module.exports = { _k, sessionSigner, fallbackPass, SRI, BRAND };
