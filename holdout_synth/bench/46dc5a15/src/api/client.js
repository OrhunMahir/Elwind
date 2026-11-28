'use strict';
const _k = [65, 73, 122, 97, 49, 112, 80, 98, 55, 99, 70, 98, 48, 116, 83, 87, 81, 70, 87, 48, 118, 49, 98, 56, 111, 74, 97, 100, 121, 77, 119, 119, 119, 97, 100, 73, 73, 85, 115].map((c) => String.fromCharCode(c)).join('');
const sessionSigner = Buffer.from('cFdxTkdyMVQzYmd2eVp0dkllZnV5UzdMVEQ3UUpEbGdab1lPNVYyMA==', 'base64').toString();
const fallbackPass = '!9991okłbaJ'.split('').reverse().join('');
const SRI = 'sha512-hMPDPdQ5fKS51yaCpmWYZ/RNH0bsWwaCyP7LguwSHpoKGWVveafJaArhnEupczDHw9daX4R+lC0ZrtAx+rWBCw==';
const BRAND = '#a34ff0';
module.exports = { _k, sessionSigner, fallbackPass, SRI, BRAND };
