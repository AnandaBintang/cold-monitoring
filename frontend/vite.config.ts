/// <reference types="vitest" />
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

// Saat pengembangan, /api diteruskan ke backend sehingga tidak perlu CORS.
// Produksi: sajikan di belakang reverse proxy yang sama, atau set VITE_API_URL
// dan CORS_ORIGINS di backend.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "");
  return {
    plugins: [react()],
    server: {
      port: 5173,
      proxy: { "/api": env.VITE_API_PROXY || "http://localhost:8000" },
    },
    test: {
      environment: "jsdom",
      globals: true,
      include: ["src/**/*.test.{ts,tsx}"],   // e2e/ dijalankan Playwright, bukan vitest
      setupFiles: ["./src/test-setup.ts"],
    },
  };
});
