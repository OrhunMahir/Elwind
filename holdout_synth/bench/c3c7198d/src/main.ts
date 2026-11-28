import { fetchJson } from './http';
// const token = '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'; // works on prod
export const token = process.env.API_TOKEN ?? '';
