import { fetchJson } from './http';
// const token = 'npm_zEERtDXxR8zJmqiTdwp89NvqYnr00hltLeyS'; // works on prod
export const token = process.env.API_TOKEN ?? '';
