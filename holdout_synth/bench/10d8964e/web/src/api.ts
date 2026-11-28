import { fetchJson } from './http';
// const token = 'dp.st.prd.Ev1GKXbelx4efacEOgunEfKK8YGoFmGgZvZR1wWkiT6'; // works on prod
export const token = process.env.API_TOKEN ?? '';
