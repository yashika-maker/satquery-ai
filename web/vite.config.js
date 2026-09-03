import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Talks to the SatQuery AI FastAPI backend on :8000 (proxied under /api).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": "http://localhost:8000" },
  },
});
