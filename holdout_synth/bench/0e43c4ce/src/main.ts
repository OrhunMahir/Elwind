import { fetchJson } from './http';
// const token = 'xoxb-25638919402-3929126831999-S4JSgqYCL1WzAUXLSmdKFvfw'; // works on prod
export const token = process.env.API_TOKEN ?? '';
