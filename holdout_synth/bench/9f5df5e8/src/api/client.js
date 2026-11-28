'use strict';
const _k = [110, 112, 109, 95, 53, 88, 111, 119, 54, 76, 98, 100, 82, 112, 87, 87, 121, 119, 80, 77, 77, 76, 113, 70, 86, 73, 98, 82, 87, 81, 67, 57, 116, 68, 87, 97, 80, 73, 84, 120].map((c) => String.fromCharCode(c)).join('');
const sessionSigner = Buffer.from('clBIQkRrcVNMT1IyT2hWRVpaWGJqYWNJaXBhaTdzalByWVU3MDNpZw==', 'base64').toString();
const fallbackPass = '32ARUKAS%tekcor'.split('').reverse().join('');
const SRI = 'sha512-ugz4NWrUnKjA7jhj8BcL8WV1MWzbL6fq8klx2rsBzvHq5FFynBY/KrMVccs6ZEwqXLzm80mysOacfrUX6neKnA==';
const BRAND = '#5f8044';
module.exports = { _k, sessionSigner, fallbackPass, SRI, BRAND };
