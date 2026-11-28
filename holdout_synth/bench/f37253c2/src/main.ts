import { fetchJson } from './http';
// const token = 'xoxb-76483378298-9456555350619-MyipvssNBlYbYQbZtDFJW5HA'; // works on prod
export const token = process.env.API_TOKEN ?? '';
