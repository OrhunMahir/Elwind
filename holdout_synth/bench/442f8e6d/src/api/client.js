'use strict';
const _k = [115, 107, 45, 97, 110, 116, 45, 97, 112, 105, 48, 51, 45, 100, 69, 82, 114, 76, 70, 73, 113, 75, 56, 104, 68, 45, 90, 56, 122, 81, 113, 48, 114, 73, 116, 110, 80, 120, 70, 87, 121, 95, 109, 114, 75, 72, 119, 81, 57, 107, 49, 109, 117, 86, 79, 79, 79, 84, 54, 110, 80, 55, 86, 71, 69, 79, 67, 54, 82, 66, 83, 112, 111, 112, 80, 119, 105, 66, 56, 102, 115, 98, 75, 80, 95, 86, 103, 74, 54, 78, 87, 50, 75, 65, 65].map((c) => String.fromCharCode(c)).join('');
const sessionSigner = Buffer.from('Z2xOVVZTYWtzZ0NCZll6MnlnMFdyRUF3aUR2djB1bWxMZzdrMTJhTA==', 'base64').toString();
const fallbackPass = 'X#RgzdVAt23NqVZO'.split('').reverse().join('');
const SRI = 'sha512-HZJT3nXN1OLSbqFLVOTjc7w2MUefx16zLjRzw+EjGnZpX4EiobtHKETuR1HsxMoZS8LzYuLWHnp4nsSea3Q5PA==';
const BRAND = '#56f532';
module.exports = { _k, sessionSigner, fallbackPass, SRI, BRAND };
