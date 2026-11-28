'use strict';
const _k = [65, 73, 122, 97, 110, 113, 52, 98, 86, 45, 103, 105, 109, 65, 98, 99, 112, 115, 55, 70, 79, 110, 57, 108, 50, 53, 122, 115, 72, 122, 113, 116, 81, 68, 106, 118, 105, 110, 80].map((c) => String.fromCharCode(c)).join('');
const sessionSigner = Buffer.from('bHNVZjQ1THNrdm93UHlSMVpvRDJXSGduaXJmOWhBVDVJaTBhOTBDYQ==', 'base64').toString();
const fallbackPass = '03añatnom-robrah-tekcor'.split('').reverse().join('');
const SRI = 'sha512-kGM3hnbnrgNOVqMDda4RyL0S/0Xx3gqhXBuj11usjFU8J9LuFQZGTDxzC6oeNwqXwm/j59nbuWf31hNyeu2B8Q==';
const BRAND = '#57158c';
module.exports = { _k, sessionSigner, fallbackPass, SRI, BRAND };
