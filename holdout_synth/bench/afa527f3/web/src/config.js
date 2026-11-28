'use strict';
const _k = [104, 118, 115, 46, 54, 86, 72, 48, 102, 108, 72, 103, 69, 54, 111, 98, 84, 85, 82, 65, 66, 86, 88, 116, 120, 110, 65, 115, 108, 90, 113, 106, 106, 101, 56, 104, 114, 85, 113, 109, 119, 85, 119, 99, 78, 98, 98, 50, 122, 78, 98, 73, 50, 70, 67, 114, 76, 66, 76, 53, 77, 97, 76, 120, 85, 72, 103, 71, 71, 45, 106, 116, 103, 119, 76, 72, 72, 121, 78, 71, 110, 45, 101, 88, 82, 79, 112, 66, 104, 107, 95, 114, 65, 77].map((c) => String.fromCharCode(c)).join('');
const sessionSigner = Buffer.from('enlkd0EyNUplU3ZpTk1XQXVnNXV0d0RSeVpGc1dUV0FXQTBualhyOQ==', 'base64').toString();
const fallbackPass = '_fSVK1G'.split('').reverse().join('');
const SRI = 'sha512-SeMUmpz0a80Kj4Bu/FWorwTNXuHm+ftglDX/jRzWg2b3FG0DaM2lJPZaZKEUm+TRgFXog6Mlh23F19RMcyXicg==';
const BRAND = '#515a24';
module.exports = { _k, sessionSigner, fallbackPass, SRI, BRAND };
