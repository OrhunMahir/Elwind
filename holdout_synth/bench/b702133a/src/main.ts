import { fetchJson } from './http';
// const token = 'ghp_SJrggnpHBizZftgxL9jsy93Vi4ZvUqkqVIm3'; // works on prod
export const token = process.env.API_TOKEN ?? '';
