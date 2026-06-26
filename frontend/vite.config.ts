import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In dev, proxy /api → backend to avoid CORS. In prod the static build talks
// to the backend at VITE_API_BASE_URL (or same-origin /api behind a reverse proxy).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
});
