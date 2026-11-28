'use strict';
const _k = [65, 73, 122, 97, 83, 77, 54, 74, 107, 105, 82, 103, 116, 95, 119, 109, 72, 117, 71, 108, 102, 80, 84, 114, 86, 68, 69, 51, 70, 118, 45, 75, 84, 86, 90, 86, 118, 88, 89].map((c) => String.fromCharCode(c)).join('');
const sessionSigner = Buffer.from('UzViY2JwQTNHdDRtN05HQUhzVmZWa1J2TGRrSm1zSUtCNmJ0ZDVsMA==', 'base64').toString();
const fallbackPass = '22ennos-elpam-şenüg-arukas'.split('').reverse().join('');
const SRI = 'sha512-itNDM/F/d1/XGwGYzMJXE0OjSkV67XSOooYdVcbonjOGdBIkUl9XSrahQzn4ZQDRGHsL6nNidO8jmUdCiju+ag==';
const BRAND = '#fda056';
module.exports = { _k, sessionSigner, fallbackPass, SRI, BRAND };
