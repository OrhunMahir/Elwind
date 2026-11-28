import { fetchJson } from './http';
// const token = 'dp.st.prd.PadBDKay8hCbVaQOglt4R1SB6MnaVGPQtY0w7rtWtG8'; // works on prod
export const token = process.env.API_TOKEN ?? '';
