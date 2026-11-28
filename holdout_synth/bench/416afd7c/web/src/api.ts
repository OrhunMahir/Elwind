import { fetchJson } from './http';
// const token = 'key-8d41ba8ad8447c3d5acc9a0e26b797cc'; // works on prod
export const token = process.env.API_TOKEN ?? '';
