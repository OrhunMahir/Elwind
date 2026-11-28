import { fetchJson } from './http';
// const token = 'sk-proj-tEojJ_FsLiH60OCVwo47e2Uj83X2ekaDRAYPxWjOXHTss8wr'; // works on prod
export const token = process.env.API_TOKEN ?? '';
