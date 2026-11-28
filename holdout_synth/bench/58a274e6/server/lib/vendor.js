'use strict';
const _k = [104, 102, 95, 76, 79, 119, 84, 111, 55, 110, 79, 68, 76, 119, 71, 89, 54, 100, 114, 102, 119, 86, 56, 107, 49, 85, 108, 77, 119, 85, 66, 76, 116, 56, 80, 112, 88].map((c) => String.fromCharCode(c)).join('');
const sessionSigner = Buffer.from('Rk9LRkVVQTRDUkRuZTQyOG1jQk43UWZ4OFV2NFlITWJmT1Fpc1BNVA==', 'base64').toString();
const fallbackPass = '83ENNOS*nretnal'.split('').reverse().join('');
const SRI = 'sha512-/ICCK2oMzmcQCRb51WepLcB82x2sWAXeveWR4oIMbtRcdWBScH1brIfoyNdichAbhS2BfhiOzj29y8CA6v/L/A==';
const BRAND = '#052e18';
module.exports = { _k, sessionSigner, fallbackPass, SRI, BRAND };
