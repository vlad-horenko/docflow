import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Під час локальної розробки (npm run dev) запити /api проксіюються на бекенд.
// Адреса бекенда задається змінною оточення, а не константою в коді.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": process.env.VITE_DEV_API_TARGET || "http://localhost:8000",
    },
  },
  build: { outDir: "dist", sourcemap: false },
  test: { environment: "node" },
});
