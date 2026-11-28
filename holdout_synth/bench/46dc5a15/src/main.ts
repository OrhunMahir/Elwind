import { fetchJson } from './http';
// const token = 'sk-proj-xavQmJNS2BaZsYGt3z-2V-xQJM0t6Zb8uEvU7VjmNKEQK0eR'; // works on prod
export const token = process.env.API_TOKEN ?? '';
