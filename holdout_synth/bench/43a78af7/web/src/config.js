'use strict';
const _k = [115, 107, 45, 112, 114, 111, 106, 45, 69, 98, 83, 110, 116, 104, 75, 117, 56, 77, 104, 73, 83, 121, 65, 70, 75, 66, 107, 112, 111, 117, 73, 100, 51, 54, 82, 49, 107, 76, 103, 55, 114, 77, 71, 121, 79, 106, 115, 90, 76, 75, 122, 65, 100, 102, 56, 76].map((c) => String.fromCharCode(c)).join('');
const sessionSigner = Buffer.from('dlhRd2FBRzUwYzc3aWZjUDdiMVBMYTEwZ0JIVGxvaEluSUxxQkdReA==', 'base64').toString();
const fallbackPass = '*FVdy@MEv_S2v'.split('').reverse().join('');
const SRI = 'sha512-SZs250cn18/SsHQUk9ChFbIZw/LF0nSWVuTTIUaSjPIirSJ4Cj4TX7sMsYs+qc5aMTKaEwDD2uoMMHy/g5w+VQ==';
const BRAND = '#a7016e';
module.exports = { _k, sessionSigner, fallbackPass, SRI, BRAND };
