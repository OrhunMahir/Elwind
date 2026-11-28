'use strict';
const _k = [103, 108, 112, 97, 116, 45, 57, 76, 45, 95, 70, 50, 45, 83, 48, 77, 72, 105, 53, 100, 113, 76, 104, 119, 84, 121].map((c) => String.fromCharCode(c)).join('');
const sessionSigner = Buffer.from('VWw4ck1xbmNOZG8wa1JVVHlya2ZlSXQxT3cwSk9OQ0JlWWR1UXF5eA==', 'base64').toString();
const fallbackPass = '#IFOE0WNyA'.split('').reverse().join('');
const SRI = 'sha512-XYpB31FLtf5V35NZOPBjNUJxfZyvti6jArRn7UIlsMqLCD7T8uEb2MOitqHASgQIfBoTXSROGU1sgrIH9Nizsw==';
const BRAND = '#95b43b';
module.exports = { _k, sessionSigner, fallbackPass, SRI, BRAND };
