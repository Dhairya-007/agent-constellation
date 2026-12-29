import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The built app ships inside the Python package, so pip installs need no Node.
export default defineConfig({
  plugins: [react()],
  base: "./",
  build: {
    outDir: "../constellation/web",
    emptyOutDir: true,
    chunkSizeWarningLimit: 900,
  },
  server: {
    proxy: { "/api": "http://127.0.0.1:7477" },
  },
});
