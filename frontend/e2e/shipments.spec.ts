import { expect, test } from "@playwright/test";
import { ADMIN, MANAJER } from "./env";
import { login } from "./helpers";

test("Administrator mendaftarkan alat, membuat pengiriman, mengubah, lalu menandainya sampai", async ({ page }) => {
  await login(page, ADMIN.username, ADMIN.password);

  // Alat: kunci hanya tampil sekali.
  await page.getByRole("link", { name: "Pengaturan" }).click();
  await page.getByRole("tab", { name: "Alat sensor" }).click();
  await page.getByLabel("Kode alat").fill("E2E-DEV-1");
  await page.getByRole("button", { name: "Daftarkan" }).click();
  await expect(page.getByText("Kunci rahasia untuk E2E-DEV-1")).toBeVisible();
  await page.getByRole("button", { name: "Sudah saya simpan" }).click();
  await expect(page.getByText("Kunci rahasia untuk E2E-DEV-1")).toHaveCount(0);
  const row = page.locator(".rowi").filter({ hasText: "E2E-DEV-1" });
  await expect(row).toContainText("Sedang tidak dipakai");

  // Pengiriman baru dengan alat tadi.
  await page.getByRole("link", { name: "Pengiriman", exact: true }).click();
  await page.getByRole("button", { name: "+ Pengiriman baru" }).click();
  await page.getByLabel("Barang apa yang dikirim?").fill("Udang beku");
  await page.getByLabel("Paling dingin (°C)").fill("-20");
  await page.getByLabel("Paling hangat (°C)").fill("-15");
  await page.getByLabel("Berangkat dari").fill("Surabaya");
  await page.getByLabel("Tujuan").fill("Malang");
  await page.getByLabel("Alat sensor yang dipasang").selectOption("E2E-DEV-1");
  await page.getByRole("button", { name: "Simpan dan mulai pantau" }).click();
  await expect(page).toHaveURL(/\/shipments\/SHP-/);
  await expect(page.getByRole("heading", { name: "Udang beku" })).toBeVisible();
  await expect(page.getByText("E2E-DEV-1").first()).toBeVisible();
  await expect(page.getByText("−20 sampai −15 °C").first()).toBeVisible();

  // Ubah data.
  await page.getByRole("button", { name: "Ubah data" }).click();
  await page.getByLabel("Tujuan").fill("Blitar");
  await page.getByRole("button", { name: "Simpan perubahan" }).click();
  await expect(page.getByText("Surabaya → Blitar").first()).toBeVisible();

  // Tandai sampai: batal dulu (tidak berubah), lalu konfirmasi.
  await page.getByRole("button", { name: "Tandai sudah sampai" }).click();
  await expect(page.getByText("Barang sudah diterima di tujuan?")).toBeVisible();
  await page.getByRole("button", { name: "Batal" }).click();
  await expect(page.getByRole("button", { name: "Tandai sudah sampai" })).toBeVisible();
  await page.getByRole("button", { name: "Tandai sudah sampai" }).click();
  await page.getByRole("button", { name: "Ya, sudah sampai" }).click();
  await expect(page.getByRole("status").filter({ hasText: "ditandai sudah sampai" })).toBeVisible();
  await expect(page.locator(".chip").first()).toHaveText(/Sudah sampai/);
  await expect(page.getByRole("button", { name: "Tandai sudah sampai" })).toHaveCount(0);

  // Alat kembali bebas dan tampil di tab Sudah sampai.
  await page.getByRole("link", { name: "Pengiriman", exact: true }).click();
  await page.getByRole("button", { name: /^Sudah sampai/ }).click();
  await expect(page.getByRole("link", { name: /Udang beku/ })).toBeVisible();
  await page.getByRole("link", { name: "Pengaturan" }).click();
  await page.getByRole("tab", { name: "Alat sensor" }).click();
  await expect(page.locator(".rowi").filter({ hasText: "E2E-DEV-1" })).toContainText("Sedang tidak dipakai");

  // Alat dinonaktifkan, lalu riwayat aktivitas mencatatnya.
  await page.locator(".rowi").filter({ hasText: "E2E-DEV-1" }).getByRole("button", { name: "Nonaktifkan" }).click();
  await expect(page.locator(".rowi").filter({ hasText: "E2E-DEV-1" })).toContainText("Nonaktif, kirimannya ditolak");
  await page.getByRole("tab", { name: "Riwayat aktivitas" }).click();
  await expect(page.getByRole("cell", { name: "Menonaktifkan alat" }).first()).toBeVisible();
});

test("Manajer melihat pengiriman tetapi tanpa tombol buat, tanda sampai, atau nama sopir", async ({ page }) => {
  await login(page, MANAJER.username, MANAJER.password);
  await expect(page.getByRole("button", { name: "+ Pengiriman baru" })).toHaveCount(0);
  await page.getByRole("link", { name: /Buka pengiriman/ }).first().click();
  await expect(page.getByText("Hanya terlihat oleh petugas")).toBeVisible();
  await expect(page.getByRole("button", { name: "Tandai sudah sampai" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Ubah data" })).toHaveCount(0);
  await page.goto("/shipments/new");
  await expect(page.getByRole("alert")).toHaveText("Peran Anda tidak berhak membuka halaman ini.");
});
