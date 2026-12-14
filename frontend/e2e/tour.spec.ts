import { expect, test } from "@playwright/test";
import { OPERATOR } from "./env";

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
