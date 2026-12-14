import { defineConfig } from "@playwright/test";

// Tes end to end: peramban sungguhan, frontend sungguhan, backend dan PostgreSQL sungguhan.
// Prasyarat: PostgreSQL di E2E_DATABASE_URL (bawaan 127.0.0.1:5433, database coldchain_e2e yang dibuat ulang
// setiap kali), backend/.venv, dan model demo (lihat e2e/README.md).
const API_PORT = 8765;
const WEB_PORT = 5174;

export default defineConfig({
  testDir: "./e2e",
  testMatch: "**/*.spec.ts",
  globalSetup: "./e2e/global-setup.ts",
  fullyParallel: false,       // satu database bersama; urutan antar berkas tidak boleh bergantung satu sama lain
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: { baseURL: `http://127.0.0.1:${WEB_PORT}`, locale: "id-ID", timezoneId: "Asia/Jakarta", trace: "retain-on-failure" },
  webServer: [
    {
      command: "sh e2e/start-backend.sh",
      url: `http://127.0.0.1:${API_PORT}/openapi.json`,
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: `npx vite --port ${WEB_PORT} --strictPort --host 127.0.0.1`,
      url: `http://127.0.0.1:${WEB_PORT}`,
      reuseExistingServer: false,
      env: { VITE_API_PROXY: `http://127.0.0.1:${API_PORT}` },
      timeout: 60_000,
    },
  ],
});
