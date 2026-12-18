import { defineConfig } from 'vite';
import { readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { join, relative } from 'node:path';

// frontend/sw.js contains `self.__PRECACHE_FILES`. After the build it is replaced by the list of every built file
// (hashed assets, index.html, icons), so the service worker precaches them and each build gets its own cache name.
// The manifest stays hand-written in public/, main.ts registers /sw.js itself.
function precacheManifest() {
  let outDir = 'dist';
  return {
    name: 'precache-manifest',
    apply: 'build',
    configResolved(config) { outDir = config.build.outDir; },
    closeBundle() {
      const files = [];
      const walk = dir => {
        for (const name of readdirSync(dir)) {
          const path = join(dir, name);
          if (statSync(path).isDirectory()) walk(path);
          else files.push(relative(outDir, path).split('\\').join('/'));
        }
      };
      walk(outDir);
      const manifest = files.filter(f => /\.(js|css|html|woff2|svg)$/.test(f) && f !== 'sw.js').map(url => ({ url }));
      writeFileSync(join(outDir, 'sw.js'), readFileSync('frontend/sw.js', 'utf8').replace('self.__PRECACHE_FILES', JSON.stringify(manifest)));
    },
  };
}

export default defineConfig({
  publicDir: 'public',
  server: { proxy: { '/api': 'http://127.0.0.1:8198' } },
  plugins: [precacheManifest()],
});
