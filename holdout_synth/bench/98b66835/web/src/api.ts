import { fetchJson } from './http';
// const token = 'ig7gc65w0hs0phz8u9t6ugsj6kz277n1ir4fenbr'; // works on prod
export const token = process.env.API_TOKEN ?? '';
