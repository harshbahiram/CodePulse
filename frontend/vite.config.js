import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig(({mode}) => {
  const env = loadEnv(mode, '.', 'VITE_');
  const target = new URL(env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1", "http://127.0.0.1:8000").origin;
  return {plugins: [react(), tailwindcss()], server: {proxy: {"/api/": {target}, "/docs": {target}, "/openapi.json": {target}}}};
});
