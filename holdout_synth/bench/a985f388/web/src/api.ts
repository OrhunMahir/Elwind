import { fetchJson } from './http';
// const token = 'gyZPZK9DNEIbj5uibgzfkI3qbcVeWMHh'; // works on prod
export const token = process.env.API_TOKEN ?? '';
