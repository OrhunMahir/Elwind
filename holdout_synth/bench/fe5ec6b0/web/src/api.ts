import { fetchJson } from './http';
// const token = 'dp.st.prd.g8oRhmwWbnbp3XKQY1MPIfk3lNIeAduGC7H1fxWUAm9'; // works on prod
export const token = process.env.API_TOKEN ?? '';
