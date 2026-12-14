import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { ADMIN, API, DATABASE_URL, MANAJER, OPERATOR } from "./env";

// Berjalan setelah backend hidup dan sebelum tes pertama: isi data lewat skenario demo
// (perangkat, pengiriman, data offline, worker deteksi) dan buat dua pengguna non-admin.
export default async function globalSetup() {
  const backend = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../backend");
  const demo = spawnSync(".venv/bin/python", ["-m", "tools.demo", "--url", API, "--admin-password", ADMIN.password], {
    cwd: backend, encoding: "utf8",
    env: { ...process.env, DATABASE_URL, MODEL_PATH: process.env.MODEL_PATH ?? "ml/models/dt-demo.joblib" },
  });
  if (demo.status !== 0) throw new Error("tools.demo gagal:\n" + demo.stdout + demo.stderr);

  const login = await fetch(`${API}/api/v1/auth/login`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username: ADMIN.username, password: ADMIN.password }),
  });
  if (!login.ok) throw new Error("Login admin gagal: " + login.status);
  const token = ((await login.json()) as { access_token: string }).access_token;
  const auth = { "Content-Type": "application/json", Authorization: `Bearer ${token}` };

  for (const [u, role] of [[MANAJER, "MANAJER"], [OPERATOR, "OPERATOR"]] as const) {
    const r = await fetch(`${API}/api/v1/users`, { method: "POST", headers: auth,
      body: JSON.stringify({ username: u.username, full_name: u.full_name, password: u.password, role }) });
    if (!r.ok) throw new Error(`Membuat ${u.username} gagal: ${r.status} ${await r.text()}`);
  }

  const list = await fetch(`${API}/api/v1/shipments`, { headers: auth });
  const shipments = (await list.json()) as { shipment_id: string }[];
  if (!shipments.length) throw new Error("Demo tidak menghasilkan pengiriman.");
  process.env.E2E_SHIPMENT = shipments[0].shipment_id;
}
