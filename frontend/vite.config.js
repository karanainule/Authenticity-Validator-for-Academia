import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ command, mode }) => {
  // Reject local settings before Vite embeds the API address in a release bundle.
  if (command === 'build') {
    const { VITE_API_URL } = loadEnv(mode, '.', 'VITE_');
    if (!VITE_API_URL?.trim()) throw new Error('Set VITE_API_URL before building DegreeGuard.');

    const url = new URL(VITE_API_URL);
    const host = url.hostname.replace(/\.$/, '');
    const local = ['localhost', '[::1]', '[::]', '0.0.0.0'].includes(host) ||
      host.endsWith('.localhost') || host.startsWith('127.');
    if (url.protocol !== 'https:' || local || url.username || url.password ||
        url.search || url.hash || !['/api', '/api/'].includes(url.pathname)) {
      throw new Error('VITE_API_URL must be a public HTTPS API address ending in /api.');
    }
  }
  return { plugins: [react()] };
});
