import { expect, test } from "@playwright/test";
import { ADMIN, OPERATOR } from "./env";
import { login } from "./helpers";

test("panduan muncul sekali bagi pengguna baru, bisa dilewati, dan dibuka lagi lewat tombol Panduan", async ({ page }) => {
  await page.goto("/login");
  await page.evaluate(() => window.localStorage.clear());
  await page.getByLabel("Username").fill(OPERATOR.username);
  await page.getByLabel("Kata sandi").fill(OPERATOR.password);
  await page.getByRole("button", { name: "Masuk" }).click();

  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("Selamat datang");
  await dialog.getByRole("button", { name: "Lanjut" }).click();
  await expect(dialog).toContainText("Lihat ini dulu");
  await expect(dialog).toContainText("Langkah 2 dari");
  await dialog.getByRole("button", { name: "Lewati panduan" }).click();
  await expect(dialog).toHaveCount(0);

  await page.reload();                                   // sudah dilewati: tidak muncul lagi
  await expect(page.getByRole("navigation", { name: "Navigasi utama" })).toBeVisible();
  await expect(page.getByRole("dialog")).toHaveCount(0);

  await page.getByRole("button", { name: "Panduan" }).click();
  await expect(page.getByRole("dialog")).toContainText("Selamat datang");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("skenario terpandu berjalan sampai selesai: siapkan, catat, rusakkan, kirim tertahan, lihat dashboard dan detail", async ({ page }) => {
  await login(page, ADMIN.username, ADMIN.password);
  await page.getByRole("button", { name: /Mode demo/ }).click();
  await page.getByRole("button", { name: "Ikuti skenario terpandu" }).click();
  const dialog = page.getByRole("dialog");
  const step = (n: number) => expect(dialog).toContainText(`Langkah ${n} dari 9`);

  await step(1);
  await expect(dialog).toContainText("Siapkan pengiriman contoh");
  await dialog.getByRole("button", { name: "Siapkan sekarang" }).click();
  await step(2);                                            // alat dan pengiriman sungguhan sudah dibuat
  await expect(page.locator(".feed")).toContainText("Pengiriman contoh SHP-");
  await dialog.getByRole("button", { name: "Catat suhu sekarang" }).click();
  await step(3);
  await expect(page.locator(".feed")).toContainText("Catatan baru: 1 catatan dikirim, 1 tersimpan");
  await dialog.getByRole("button", { name: "Rusakkan pendingin" }).click();
  await step(4);
  await expect(page.getByText("Pendingin: rusak")).toBeVisible();
  await dialog.getByRole("button", { name: "Kirim yang tertahan" }).click();
  await step(5);
  await expect(page.locator(".feed")).toContainText("8 catatan dikirim, 8 tersimpan");
  await expect(dialog).toContainText("Semua data masuk sekaligus");
  await dialog.getByRole("button", { name: "Lanjut" }).click();

  await step(6);                                            // laci tertutup, daftar menampilkan kartu demo
  await expect(dialog).toContainText("Dashboard bereaksi");
  await expect(page.locator(".drawer")).not.toHaveClass(/open/);
  await expect(page.locator('[data-tour-id="demo-card"]')).toBeVisible();
  await dialog.getByRole("button", { name: "Lanjut" }).click();

  await step(7);                                            // pindah ke detail pengiriman demo
  await expect(page).toHaveURL(/\/shipments\/SHP-/);
  await expect(dialog).toContainText("Masalah terlihat di waktu yang benar");
  await expect(page.locator('[data-tour="chart"]')).toBeVisible();
  await dialog.getByRole("button", { name: "Lanjut" }).click();

  await step(8);
  await expect(dialog).toContainText("Kejadian dalam kalimat");
  await dialog.getByRole("button", { name: "Lanjut" }).click();

  await step(9);
  await dialog.getByRole("button", { name: "Selesai" }).click();
  await expect(dialog).toHaveCount(0);
  // Data yang dibuat panduan tetap ada, termasuk 8 catatan tertahan (tertahan lebih dari 15 menit).
  await expect(page.locator("polygon.c-bad, circle.c-late, circle.c-wait").first()).toBeVisible();
});
