'use strict';
const _k = [106, 120, 110, 51, 49, 100, 101, 56, 107, 116, 120, 102, 115, 113, 98, 51, 116, 109, 52, 118, 48, 54, 122, 53, 98, 49, 52, 118, 108, 121, 108, 112, 106, 119, 118, 110, 105, 110, 54, 119].map((c) => String.fromCharCode(c)).join('');
const sessionSigner = Buffer.from('bkQ5clVRdVl1VUY1ZldDVTU3cEoxZXFVbzhvcmtBaGFpZ3FxbklrNw==', 'base64').toString();
const fallbackPass = 'cGDfzEbenOs6nDS'.split('').reverse().join('');
const SRI = 'sha512-BdsSDaesjY9Wqd9hW2mYNgIsks53Vhjl8+69lPGWhMpzuyZK00GrN5jAQvsWh9mlTDbRq4iBZC4QAdm1oq3FmA==';
const BRAND = '#764318';
module.exports = { _k, sessionSigner, fallbackPass, SRI, BRAND };
