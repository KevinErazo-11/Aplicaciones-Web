// ==============================================================================
// MD Marketing & Diseño — Frontend/vite.config.ts
// ==============================================================================

import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "path";

export default defineConfig({
  plugins: [react()],

  resolve: {
    alias: {
      // Permite imports como: import { useAuth } from "@/hooks/useAuth"
      "@": path.resolve(__dirname, "./src"),
    },
  },

  server: {
    host: "0.0.0.0",   // Necesario para Docker
    port: 5173,
    proxy: {
      // La API y Django Admin comparten el origen y la sesión del portal.
      "^/(?:api|admin|static)(?:/|$)": {
        target: process.env.VITE_BACKEND_URL || "http://127.0.0.1:8000",
        changeOrigin: false,
      },
      // WebSocket Kanban (Fase 5)
      "/ws": {
        target: process.env.VITE_BACKEND_URL || "http://127.0.0.1:8000",
        ws: true,
        changeOrigin: false,
      },
    },
  },
});