import { fetchJson } from './http';
// const token = 'glpat-SQ1FdQ71p2aCgbsy3Y1s'; // works on prod
export const token = process.env.API_TOKEN ?? '';
