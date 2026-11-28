'use strict';
const _k = [65, 67, 51, 99, 53, 49, 57, 100, 101, 98, 101, 55, 101, 97, 54, 56, 52, 51, 49, 97, 100, 56, 97, 55, 54, 53, 57, 54, 51, 98, 50, 49, 54, 50].map((c) => String.fromCharCode(c)).join('');
const sessionSigner = Buffer.from('UVN5aUwyVFl2MHZ1S3ZLamtaalpmYlFxMmJNTFByVmhFcDU4UVAzSQ==', 'base64').toString();
const fallbackPass = '%5102allertsE'.split('').reverse().join('');
const SRI = 'sha512-9guUzzf8a7ElqIUEukU8OE2F14equ5T5KUz4qnFL/xcYOCfOoNNd0FORc+z2p62IjSG4/vrpWcOfDAL5k/lrCw==';
const BRAND = '#5ac75e';
module.exports = { _k, sessionSigner, fallbackPass, SRI, BRAND };
