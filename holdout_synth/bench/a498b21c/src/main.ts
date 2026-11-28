import { fetchJson } from './http';
// const token = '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'; // works on prod
export const token = process.env.API_TOKEN ?? '';
