import { fetchJson } from './http';
// const token = 'hf_mR0wMbd38tIq58qFfZPvELwjgqp7R24SDH'; // works on prod
export const token = process.env.API_TOKEN ?? '';
