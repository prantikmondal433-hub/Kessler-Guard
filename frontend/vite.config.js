import { defineConfig } from 'vite';
import cesium from 'vite-plugin-cesium';
import path from 'path';

export default defineConfig({
  plugins: [cesium()],
  server: {
    port: 5173,
    fs: {
      allow: ['..']
    }
  }
});
