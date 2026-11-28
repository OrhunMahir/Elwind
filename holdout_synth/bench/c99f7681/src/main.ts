import { fetchJson } from './http';
// const token = 'xoxb-72464276897-8931137179059-9I4GHFcnzRqiVrs7ztrC0reH'; // works on prod
export const token = process.env.API_TOKEN ?? '';
