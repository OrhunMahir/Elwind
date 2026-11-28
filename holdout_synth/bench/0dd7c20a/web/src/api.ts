import { fetchJson } from './http';
// const token = 'e7rzfhlcxi94jkq2yyjx8f97b6ud30cjveunwauj'; // works on prod
export const token = process.env.API_TOKEN ?? '';
