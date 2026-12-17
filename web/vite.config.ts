import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  // RIPARIA_BASE=/riparia/ builds for a subfolder (e.g. GitHub Pages).
  base: process.env.RIPARIA_BASE || "/",
  plugins: [react()],
  server: {
    proxy: {
      "/api": "http://localhost:8000",
      "/ws": { target: "ws://localhost:8000", ws: true },
    },
  },
});
