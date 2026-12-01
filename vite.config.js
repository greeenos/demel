import { defineConfig } from 'vite';
import { VitePWA } from 'vite-plugin-pwa';
// frontend/sw.js is bundled by vite-plugin-pwa, which injects the list of hashed build files (precache).
// The manifest stays hand-written in public/, main.ts registers /sw.js itself.
export default defineConfig({
  publicDir: 'public',
  server: { proxy: { '/api': 'http://127.0.0.1:8198' } },
  plugins: [VitePWA({ strategies: 'injectManifest', srcDir: 'frontend', filename: 'sw.js', manifest: false, injectRegister: false, injectManifest: { globPatterns: ['**/*.{js,css,html,woff2,svg}'] } })],
});
