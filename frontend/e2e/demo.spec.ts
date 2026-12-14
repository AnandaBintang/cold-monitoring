import { expect, test } from "@playwright/test";
import { ADMIN, OPERATOR } from "./env";
import { login } from "./helpers";

test("Mode demo hanya untuk Administrator", async ({ page }) => {
  await login(page, OPERATOR.username, OPERATOR.password);
  await expect(page.getByRole("button", { name: /Mode demo/ })).toHaveCount(0);
});

test("Mode demo mengirim data sungguhan: tersimpan, dobel dikenali, data rusak dan alat palsu ditolak", async ({ page }) => {
  await login(page, ADMIN.username, ADMIN.password);
  await page.getByRole("button", { name: /Mode demo/ }).click();
  await page.getByRole("button", { name: "Siapkan sekarang" }).click();
  await expect(page.getByText(/Pengiriman contoh SHP-.* dibuat/)).toBeVisible();

  await page.getByRole("button", { name: /Tanpa sinyal 40 menit/ }).click();
  await expect(page.locator(".feed")).toContainText("8 catatan dikirim, 8 tersimpan");

  await page.locator("details.tech summary").click();
  await page.getByRole("button", { name: /Kirim data yang sama dua kali/ }).click();
  await expect(page.locator(".feed")).toContainText("8 dobel");
  await page.getByRole("button", { name: /Kirim data rusak/ }).click();
  await expect(page.locator(".feed")).toContainText("2 rusak (ditolak)");
  await page.getByRole("button", { name: /Coba alat palsu/ }).click();
  await expect(page.locator(".feed")).toContainText("alat tidak dikenal atau kuncinya salah");

  // Pengiriman contoh muncul di daftar, dengan data yang tertahan.
  await page.getByRole("button", { name: "Tutup" }).first().click();
  await page.goto("/");
  await expect(page.getByRole("link", { name: /Vaksin \(demo\)/ })).toBeVisible();
});
