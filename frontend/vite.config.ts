import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  // Ketcher expects a few Node globals in the browser bundle.
  define: { global: "globalThis" },
  server: {
    port: 5173,
    proxy: {
      // Backend API + WebSocket during dev.
      // Use 127.0.0.1 (not "localhost"): on dual-stack hosts "localhost" can
      // resolve to IPv6 ::1 while uvicorn binds IPv4, breaking every API call.
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        rewrite: (p) => p.replace(/^\/api/, ""),
      },
      "/ws": { target: "ws://127.0.0.1:8000", ws: true },
    },
  },
});
