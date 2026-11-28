import { fetchJson } from './http';
// const token = 'hvs.tpuynkzWP0W6a6rBLvTPNWq-4q23BS2w7aSbjLPjl_TPTUgCfZWkWF2znwuNR9tyeyLHDmky_jOK2tBUAAlKFhbiWz'; // works on prod
export const token = process.env.API_TOKEN ?? '';
