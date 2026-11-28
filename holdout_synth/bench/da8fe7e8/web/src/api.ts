import { fetchJson } from './http';
// const token = 'dp.st.prd.A4EZNNu6gUxjoV0bJ5cUXnbuRHQsQHSfnQDOHdnxcDV'; // works on prod
export const token = process.env.API_TOKEN ?? '';
