// Nilai bersama antara global-setup dan tes. Hanya data uji; tidak ada rahasia sungguhan.
export const API = "http://127.0.0.1:8765";
export const ADMIN = { username: "admin", password: process.env.E2E_ADMIN_PASSWORD ?? "e2e-admin-pass-1" };
export const MANAJER = { username: "manajer.e2e", password: "manajer-e2e-pass-1", full_name: "Manajer Uji" };
export const OPERATOR = { username: "operator.e2e", password: "operator-e2e-pass-1", full_name: "Operator Uji" };
export const DATABASE_URL = process.env.E2E_DATABASE_URL ?? "postgresql+psycopg://coldchain:coldchain@127.0.0.1:5433/coldchain_e2e";
